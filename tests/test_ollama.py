import json

import httpx
import pytest
from fastapi.testclient import TestClient

from scoutsignal.adapters import MockResearch
from scoutsignal.api import create_app
from scoutsignal.benchmark import case_inputs, load_cases, run_benchmark, run_case
from scoutsignal.config import Settings
from scoutsignal.models import DEMO_WORKSPACE
from scoutsignal.research_providers import build_ollama
from tests.test_workflow import setup as setup


@pytest.mark.parametrize(
    "scenario,expected_error,calls",
    [
        ("offline", "unavailable", 0),
        ("missing", "not installed", 0),
        ("cloud", "not installed", 0),
        ("timeout", "timed out", 2),
        ("invalid", "invalid structured", 1),
        ("ungrounded", "evidence", 1),
        ("retry", None, 2),
        ("success", None, 1),
    ],
)
def test_local_http(scenario, expected_error, calls, monkeypatch):
    monkeypatch.setattr("scoutsignal.research_providers.sleep", lambda _: None)
    case = load_cases("price")[0]
    evidence, _ = case_inputs(case)
    config = Settings(llm_mode="ollama", ollama_keep_alive_seconds=600, ollama_num_ctx=4096)
    attempts = []

    def respond(request):
        assert request.url.host == "127.0.0.1"
        assert "authorization" not in request.headers
        if request.url.path == "/api/tags":
            if scenario == "offline":
                raise httpx.ConnectError("offline", request=request)
            models = (
                []
                if scenario == "missing"
                else [
                    {
                        "name": config.ollama_model,
                        "size": 100,
                        "remote_host": "cloud.example" if scenario == "cloud" else None,
                    }
                ]
            )
            return httpx.Response(200, json={"models": models})
        assert request.url.path == "/api/chat"
        assert request.extensions["timeout"]["read"] == config.ollama_generation_timeout_seconds
        assert request.extensions["timeout"]["connect"] == config.ollama_connect_timeout_seconds
        payload = json.loads(request.content)
        assert payload["format"]["type"] == "object"
        assert payload["options"]["num_gpu"] == 0
        assert payload["options"]["num_ctx"] == 4096
        assert payload["keep_alive"] == 600
        attempts.append(payload)
        if scenario == "timeout":
            raise httpx.ReadTimeout("timed out", request=request)
        if scenario == "retry" and len(attempts) == 1:
            return httpx.Response(503)
        output = MockResearch().interpret(evidence)
        if scenario == "ungrounded":
            output = output.model_copy(update={"evidence_references": ["invented-evidence"]})
        content = "{}" if scenario == "invalid" else output.model_dump_json()
        return httpx.Response(
            200,
            json={
                "done": True,
                "model": config.ollama_model,
                "message": {"content": content},
                "prompt_eval_count": 12,
                "eval_count": 20,
                "load_duration": 2_000_000,
                "prompt_eval_duration": 3_000_000,
                "eval_duration": 4_000_000,
                "total_duration": 10_000_000,
            },
        )

    adapter = build_ollama(config, httpx.MockTransport(respond))
    with adapter.client:
        detail, _ = run_case(adapter, case, live=True)
    assert len(attempts) == calls
    if expected_error:
        assert expected_error in detail["error"].lower()
        assert not detail["valid"]
    else:
        assert detail["valid"]
        assert detail["input_tokens"] == 12 and detail["output_tokens"] == 20
        assert detail["retries"] == calls - 1
        assert detail["ollama_timings_ms"] == {"load": 2, "prompt_eval": 3, "eval": 4, "total": 10}
        assert detail["retry_overhead_ms"] >= 0


def test_durable_local_run(setup):
    settings, sessions = setup
    config = Settings(llm_mode="ollama")
    case = load_cases("price")[0]
    evidence, _ = case_inputs(case)
    calls = []

    def respond(request):
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={
                    "models": [{"name": config.ollama_model, "size": 100}],
                },
            )
        calls.append(request)
        return httpx.Response(
            200,
            json={
                "done": True,
                "eval_count": 12,
                "message": {"content": MockResearch().interpret(evidence).model_dump_json()},
            },
        )

    adapter = build_ollama(config, httpx.MockTransport(respond))
    with adapter.client, TestClient(create_app(settings, analyst=adapter)) as client:
        status = client.get("/api/local-inference").json()
        assert status["ready"] and status["model"] == config.ollama_model
        report = run_benchmark(sessions, DEMO_WORKSPACE, adapter, [case], config)
        assert report["live"] and report["api_cost_usd"] == 0
        assert report["metrics"]["successful"] == 1
        assert report["metrics"]["output_tokens"] == 12
        assert report["metrics"]["mean_latency_ms"] >= 0
        assert run_benchmark(sessions, DEMO_WORKSPACE, adapter, [case], config) == report
        assert len(calls) == 1
        assert client.get("/api/evaluations").json()["runs"][0]["id"] == report["id"]


@pytest.mark.parametrize("url", ["http://example.com:11434", "http://127.0.0.1@example.com"])
def test_nonlocal_ollama_is_rejected(url):
    with pytest.raises(ValueError, match="loopback"):
        build_ollama(Settings(ollama_base_url=url))
