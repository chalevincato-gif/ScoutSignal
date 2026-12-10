import json

import httpx
import pytest

from scoutsignal.adapters import ChangeDetectionMonitor, CompatibleAnalyst, MockAnalyst
from scoutsignal.domain import Evidence, WorkflowError, extract_evidence

WATCH_ID = "16cfd367-9673-45c0-aa1d-33f3c64ae698"


def test_watch_registration_reconciles_lost_response_and_reads_history():
    watches = {}
    base = "/api/v1/watch"

    def handler(request):
        assert request.headers["x-api-key"] == "test-key"
        path = request.url.path
        if path == base and request.method == "POST":
            data = json.loads(request.content)
            assert data["fetch_backend"] == "html_requests"
            assert data["notification_muted"] is True
            watches[WATCH_ID] = data
            raise httpx.ReadTimeout("Response lost", request=request)
        if path == base:
            return httpx.Response(200, json=watches)
        if path == f"{base}/{WATCH_ID}/history":
            return httpx.Response(
                200, json={"300": "unused path", "100": "unused", "200": "unused"}
            )
        return httpx.Response(200, text=path.rsplit("/", 1)[1])

    with httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="http://monitor/api/v1/",
        headers={"x-api-key": "test-key"},
    ) as client:
        monitor = ChangeDetectionMonitor(client)
        with pytest.raises(WorkflowError, match="connection failed"):
            monitor.register("page", "https://example.com/")
        assert monitor.register("page", "https://example.com/") == WATCH_ID
        assert [(item.timestamp, item.text) for item in monitor.snapshots(WATCH_ID, 100)] == [
            (200, "200"),
            (300, "300"),
        ]


def test_analysis_adapter_validates_json_and_rejects_model_supplied_facts():
    evidence = [Evidence(id="added-1", kind="added", snapshot_id="new", quote="Save $10")]
    expected = MockAnalyst().interpret(evidence)
    payload = expected.model_dump()

    def handler(request):
        assert request.url.path == "/v1/chat/completions"
        body = json.loads(request.content)
        assert body["model"] == "test-model"
        assert json.loads(body["messages"][1]["content"])[0]["quote"] == "Save $10"
        return httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(payload)}}]}
        )

    with httpx.Client(
        transport=httpx.MockTransport(handler), base_url="http://analyst/v1/"
    ) as client:
        adapter = CompatibleAnalyst(client, "test-model")
        assert adapter.interpret(evidence) == expected
        payload["observed_facts"] = ["invented fact"]
        with pytest.raises(WorkflowError, match="invalid output"):
            adapter.interpret(evidence)


def test_evidence_tracks_occurrences_and_source_snapshots():
    assert [
        (item.kind, item.snapshot_id, item.quote)
        for item in extract_evidence("old", "One\nOne\nTwo", "new", "Two\nOne\nThree")
    ] == [
        ("removed", "old", "One"),
        ("added", "new", "Three"),
    ]
    assert extract_evidence("old", "Two\nOne", "new", "One\nTwo") == []


@pytest.mark.parametrize(
    ("browser", "backend"), [(False, "html_requests"), (True, "html_webdriver")]
)
def test_watch_create_reads_provider_uuid(browser, backend):
    def handler(request):
        assert request.url.path == "/api/v1/watch"
        if request.method == "GET":
            return httpx.Response(200, json={})
        assert json.loads(request.content) == {
            "url": "https://example.com/",
            "title": "ScoutSignal test-page",
            "fetch_backend": backend,
            "notification_muted": True,
        }
        return httpx.Response(201, json={"uuid": WATCH_ID})

    with httpx.Client(
        transport=httpx.MockTransport(handler), base_url="http://monitor/api/v1/"
    ) as client:
        monitor = ChangeDetectionMonitor(client, browser=browser)
        assert monitor.register("test-page", "https://example.com/") == WATCH_ID
