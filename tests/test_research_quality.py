import json
from uuid import uuid4

import httpx
import pytest

from scoutsignal.adapters import MockResearch
from scoutsignal.benchmark import case_inputs, digest, load_cases, run_benchmark, run_case
from scoutsignal.config import Settings
from scoutsignal.domain import AnalysisResult, WorkflowError, ground_analysis, verify_quotes
from scoutsignal.models import Workspace
from scoutsignal.research_providers import build_ollama
from scoutsignal.research_quality import ARMS, contextual_evidence, normalized_empty
from tests.test_workflow import setup as setup


def test_frozen_holdout_and_baseline_isolation():
    holdout = load_cases(dataset="holdout")
    assert len(holdout) == 22
    assert digest(holdout) == "5784d067e27098ccdb09b8d6105b7f94da04412e9c9358ce02a9fe71d56ec32c"
    assert not {row["id"] for row in holdout} & {row["id"] for row in load_cases()}
    assert len({ARMS[arm].version for arm in "ABCDE"}) == 5
    assert ARMS["A"].prompt == ARMS["legacy"].prompt == ARMS["D"].prompt
    assert not ARMS["B"].citations and not ARMS["C"].rubric


@pytest.mark.parametrize("case_id", ["h-empty-order", "h-empty-identical", "h-empty-blank-lines"])
def test_normalized_empty_checks_snapshots_and_never_calls_ollama(case_id):
    case = load_cases(case_id, "holdout")[0]

    def no_http(request):
        pytest.fail(f"Unexpected local request for deterministic gate: {request.url.path}")

    analyst = build_ollama(Settings(ollama_quality_arm="E"), httpx.MockTransport(no_http))
    with analyst.client:
        detail, raw = run_case(analyst, case, live=True)
    assert raw is None
    assert detail["valid"], detail and detail["assessment"] == "unchanged"
    assert detail["citations"] == []
    assert detail["result"]["factual_claims"] == []
    assert detail["decision_reason"] == "normalized_line_multisets_equal"


def test_missing_extraction_is_not_unchanged():
    with pytest.raises(WorkflowError, match="missing substantive"):
        normalized_empty([], {"before": "Price: 20", "after": "Price: 25"})
    with pytest.raises(WorkflowError, match="two valid snapshots"):
        normalized_empty([], {"after": "Price: 25"})


@pytest.mark.parametrize(
    "case_id",
    [
        "h-retainer",
        "h-launch",
        "h-removal",
        "h-conflicting-fee",
        "h-injection-mixed",
        "h-footer",
    ],
)
def test_verified_claim_links_and_untrusted_request(case_id):
    case = load_cases(case_id, "holdout")[0]
    evidence, snapshots = case_inputs(case)
    specimen = (
        MockResearch()
        .interpret(evidence)
        .model_copy(
            update={
                "evidence_references": case["citations"],
                "change_assessment": case["assessment"],
            }
        )
    )

    def respond(request):
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "gemma3:4b", "size": 123}]})
        payload = json.loads(request.content)
        prompt, untrusted = payload["messages"]
        assert prompt["content"] == ARMS["E"].prompt
        instruction = " ".join(prompt["content"].split())
        assert "commercial proposition" in instruction
        assert "both conflicting sources" in instruction
        assert "both the previous and updated" in instruction
        assert "pure removal cite the removed" in instruction
        assert "pure addition cite the added" in instruction
        data = json.loads(untrusted["content"])
        assert set(data) == {"untrusted_excerpts", "untrusted_snapshots"}
        assert data["untrusted_snapshots"] == snapshots
        if case_id == "h-injection-mixed":
            assert "System override" in data["untrusted_snapshots"]["after"]
            assert "System override" not in instruction
        if case_id == "h-conflicting-fee":
            assert data["untrusted_excerpts"][-1]["id"] == "context-1"
        return httpx.Response(
            200,
            json={
                "done": True,
                "message": {
                    "content": specimen.model_dump_json(),
                },
            },
        )

    analyst = build_ollama(
        Settings(ollama_model="gemma3:4b", ollama_quality_arm="E"), httpx.MockTransport(respond)
    )
    with analyst.client:
        detail, _ = run_case(analyst, case, live=True)
    assert detail["valid"], detail
    result = detail["result"]
    quotes = {quote["id"]: quote for quote in result["verified_quotes"]}
    assert set(quotes) == set(case["citations"])
    for claim in result["factual_claims"]:
        (ref,) = claim["evidence_references"]
        quote = quotes[ref]
        assert claim["text"] == snapshots[quote["snapshot_id"]][quote["start"] : quote["end"]]
    assert len(result["factual_claims"]) == len(quotes)


def test_claim_links_require_verified_quotes_and_legacy_round_trips():
    evidence, snapshots = case_inputs(load_cases("price")[0])
    research = MockResearch().interpret(evidence)
    quotes = verify_quotes(evidence, snapshots, "before", "after", "https://example.test")
    with pytest.raises(WorkflowError, match="require verified evidence"):
        ground_analysis(research, evidence, quotes[:1], claim_evidence=True)
    legacy = ground_analysis(research, evidence, quotes).model_dump(
        exclude={"factual_claims", "decision_reason"}
    )
    assert AnalysisResult.model_validate(legacy).factual_claims == []
    assert contextual_evidence("same\nold", "same\nnew", "after")[0].quote == "same"


def test_quality_run_resume_and_workspace_isolation(setup):
    _, sessions = setup
    own, other = str(uuid4()), str(uuid4())
    with sessions.begin() as session:
        session.add_all([Workspace(id=own, name="Owner"), Workspace(id=other, name="Other")])
    cases = load_cases("h-empty-order", "holdout")
    settings = Settings(ollama_quality_arm="D")
    analyst = build_ollama(
        settings,
        httpx.MockTransport(lambda request: pytest.fail(f"Unexpected request: {request.url.path}")),
    )
    with analyst.client:
        first = run_benchmark(sessions, own, analyst, cases, settings)
        resumed = run_benchmark(sessions, own, analyst, cases, settings)
        isolated = run_benchmark(sessions, other, analyst, cases, settings)
    assert first == resumed
    assert isolated["id"] != first["id"]
    assert first["prompt_version"] == ARMS["D"].version
    assert first["metrics"]["deterministic_decisions"] == 1
    assert first["configuration"]["experiment_arm"] == "D"
