import json
from concurrent.futures import ThreadPoolExecutor
from time import time

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from scoutsignal.adapters import MockResearch
from scoutsignal.api import create_app
from scoutsignal.benchmark import (
    case_inputs,
    claim_case,
    load_cases,
    run_benchmark,
    run_case,
)
from scoutsignal.evaluate import evaluate
from scoutsignal.evaluation_api import RUBRIC
from scoutsignal.models import (
    DEMO_WORKSPACE,
    EvaluationCaseResult,
    WorkspaceMembership,
)
from scoutsignal.prompts import SYSTEM_PROMPT
from scoutsignal.research_providers import build_research_provider
from tests.test_research import adapter_settings, provider_response
from tests.test_v02 import register
from tests.test_workflow import setup as setup


def test_dataset_annotations_and_reproducibility():
    cases = load_cases()
    assert len(cases) >= 30
    assert len({case["id"] for case in cases}) == len(cases)
    for case in cases:
        evidence, _ = case_inputs(case)
        refs = {item.id: (item.snapshot_id, item.quote) for item in evidence}
        assert case["interpretation_boundaries"] and case["experiment_characteristics"]
        assert [item["reference"] for item in case["expected_observed_facts"]] == case["citations"]
        assert set(case["citations"]) <= set(case["valid_evidence_references"]) <= set(refs)
        for fact in case["expected_observed_facts"]:
            assert refs[fact["reference"]] == (fact["snapshot"], fact["quote"])
    reports = [evaluate(MockResearch()) for _ in range(2)]
    for report in reports:
        report["metrics"].pop("mean_latency_ms")
        for detail in report["details"]:
            detail.pop("latency_ms")
    assert reports[0] == reports[1]


def test_identical_provider_inputs():
    case = load_cases("conflicting-price")[0]
    captured = {}
    for provider in ("openai", "anthropic"):

        def respond(request):
            payload = json.loads(request.content)
            captured[provider] = (
                payload.get("instructions", payload.get("system")),
                json.loads(
                    payload["input"] if provider == "openai" else payload["messages"][0]["content"]
                ),
            )
            evidence, _ = case_inputs(case)
            output = MockResearch().interpret(evidence).model_dump_json()
            return httpx.Response(200, json=provider_response(provider, output))

        adapter = build_research_provider(adapter_settings(provider), httpx.MockTransport(respond))
        try:
            assert run_case(adapter, case, live=True)[0]["valid"]
        finally:
            adapter.client.close()
    assert captured["openai"] == captured["anthropic"]
    assert captured["openai"][0] == SYSTEM_PROMPT
    assert "FAQ" in captured["openai"][1]["untrusted_snapshots"]["after"]


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_paid_evaluation_rejected_before_request(setup, provider):
    settings, sessions = setup

    def respond(request):
        pytest.fail("An evaluation attempted to contact a paid provider")

    config = adapter_settings(provider)
    adapter = build_research_provider(config, httpx.MockTransport(respond))
    try:
        with TestClient(create_app(settings)):
            with pytest.raises(ValueError, match="only mock and local Ollama"):
                run_benchmark(sessions, DEMO_WORKSPACE, adapter, load_cases()[:1], config, True)
    finally:
        adapter.client.close()


def test_interrupted_case_not_reissued_and_atomic_claim(setup):
    settings, sessions = setup
    cases = load_cases()[:2]
    with TestClient(create_app(settings)):
        report = run_benchmark(
            sessions, DEMO_WORKSPACE, MockResearch(), cases, replicate="concurrency"
        )
        synthetic = {**cases[0], "id": "claim-fixture"}
        with ThreadPoolExecutor(max_workers=2) as pool:
            claims = list(
                pool.map(lambda _: claim_case(sessions, report["id"], synthetic), range(2))
            )
        assert sorted(state for state, _ in claims) == ["claimed", "existing"]
        case_id = next(id for _, id in claims if id)
        with sessions.begin() as session:
            session.get(EvaluationCaseResult, case_id).started_at = int(time()) - 301
        assert claim_case(sessions, report["id"], synthetic) == ("existing", None)
        with sessions() as session:
            row = session.get(EvaluationCaseResult, case_id)
            assert row.status == "failed"
            assert "Interrupted" in row.detail["error"]


def test_blind_review_workspace_access_and_disagreements(setup):
    settings, sessions = setup
    settings = settings.model_copy(update={"auth_mode": "authenticated"})
    cases = load_cases()[:2]
    with (
        TestClient(create_app(settings)) as owner,
        TestClient(create_app(settings)) as reviewer,
        TestClient(create_app(settings)) as outsider,
    ):
        _, own = register(owner)
        _, other = register(reviewer)
        register(outsider)
        with sessions.begin() as session:
            session.add(
                WorkspaceMembership(
                    workspace_id=own["workspace_id"], user_id=other["user_id"], role="reviewer"
                )
            )
            membership = session.get(WorkspaceMembership, (other["workspace_id"], other["user_id"]))
            session.delete(membership)
        # Login selects the only remaining membership.
        from tests.test_v02 import PASSWORD

        assert (
            reviewer.post(
                "/api/auth/login", json={"email": other["email"], "password": PASSWORD}
            ).status_code
            == 200
        )
        reviewer.headers["x-csrf-token"] = reviewer.get("/api/auth/me").json()["csrf"]
        first = run_benchmark(sessions, own["workspace_id"], MockResearch(), cases)
        second = run_benchmark(
            sessions, own["workspace_id"], MockResearch(), cases, replicate="comparison"
        )
        assert first["id"] != second["id"]
        assert outsider.get("/api/evaluations").json()["runs"] == []
        assert reviewer.get("/api/evaluations").json()["runs"] == []
        created = owner.post(
            "/api/evaluations/reviews",
            json={
                "name": "Blind trial",
                "minimum_reviewers": 2,
                "run_ids": [first["id"], second["id"]],
            },
        )
        assert created.status_code == 201, created.text
        path = "/api/evaluations/reviews/" + created.json()["id"]
        assert outsider.get(path + "/packet").status_code == 404
        assert reviewer.get(path + "/results").status_code == 409
        packet = reviewer.get(path + "/packet").json()
        assert len(packet["samples"]) == 4
        assert [item["blind_id"] for item in packet["samples"]] == sorted(
            item["blind_id"] for item in packet["samples"]
        )
        assert first["id"] not in json.dumps(packet)
        assert "mock-research-v1" not in json.dumps(packet)
        assert all(
            set(item) == {"blind_id", "before", "after", "research"} for item in packet["samples"]
        )

        def score(value):
            return [
                {
                    "blind_id": item["blind_id"],
                    "scores": dict.fromkeys(RUBRIC, value),
                    "comment": "Fixture review",
                }
                for item in packet["samples"]
            ]

        assert owner.post(path + "/import", json=score(3)).json() == {"submitted": 4}
        assert owner.post(path + "/import", json=score(3)).json() == {"submitted": 0}
        assert owner.post(path + "/import", json=score(2)).status_code == 409
        assert owner.post(path + "/publish").status_code == 409
        assert reviewer.post(path + "/import", json=score(5)).json() == {"submitted": 4}
        assert reviewer.post(path + "/publish").status_code == 403
        assert owner.post(path + "/publish").json() == {"published": True}
        assert reviewer.get("/api/evaluations").json()["runs"]
        result = reviewer.get(path + "/results").json()
        assert len(result) == 2
        dimension = result[0]["dimensions"]["factual_accuracy"]
        assert dimension["ratings"] == 4
        assert dimension["exact_agreement"] == 0
        assert dimension["mean_absolute_disagreement"] == 2
        assert len(result[0]["submissions"][0]["individual_scores"]) == 2
        assert outsider.get(path + "/results").status_code == 404
        assert owner.get("/api/evaluations/export").json()["published_reviews"]
        assert reviewer.post(path + "/import", json=score(5)).status_code == 409
        with sessions() as session:
            assert session.scalar(
                select(EvaluationCaseResult.id)
                .where(EvaluationCaseResult.run_id == first["id"])
                .limit(1)
            )
        with sessions.begin() as session:
            unavailable = session.scalar(
                select(EvaluationCaseResult).where(
                    EvaluationCaseResult.run_id == second["id"],
                    EvaluationCaseResult.case_key == cases[1]["id"],
                )
            )
            unavailable.status = "failed"
        matched = owner.post(
            "/api/evaluations/reviews",
            json={
                "name": "Matched trial",
                "run_ids": [first["id"], second["id"]],
                "matched_cases_only": True,
            },
        )
        assert matched.status_code == 201, matched.text
        assert matched.json()["samples"] == 2
        assert matched.json()["excluded"] == 1
