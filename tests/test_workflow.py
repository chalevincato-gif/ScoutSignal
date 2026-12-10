import os
from time import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from scoutsignal.adapters import MockAnalyst, MockMonitor
from scoutsignal.api import create_app
from scoutsignal.config import Settings
from scoutsignal.database import make_engine, make_sessions
from scoutsignal.models import Base, WorkflowRun


@pytest.fixture
def setup(tmp_path):
    db_url = os.getenv("SCOUTSIGNAL_TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    engine = make_engine(db_url)
    if not os.getenv("SCOUTSIGNAL_TEST_DATABASE_URL"):
        Base.metadata.create_all(engine)
    yield Settings(database_url=db_url, monitor_mode="mock", llm_mode="mock"), make_sessions(engine)
    engine.dispose()


def create_page(client):
    name = "Fieldwork " + uuid4().hex
    brand = client.post("/api/brands", json={"name": name})
    assert brand.status_code == 201, brand.text
    assert client.post("/api/brands", json={"name": name}).status_code == 409
    brand_id = brand.json()["id"]
    competitors = f"/api/brands/{brand_id}/competitors"
    assert (
        client.post(competitors, json={"name": "Invalid", "url": "file:///test"}).status_code == 422
    )
    page = client.post(
        competitors, json={"name": "Northline", "url": "https://example.com/pricing"}
    )
    assert page.status_code == 201, page.text
    return f"/api/brands/{brand_id}/dashboard", page.json()["id"]


def post_ok(client, path, count):
    response = client.post(path)
    assert response.status_code == 200, response.text
    assert response.json() == {"count": count}


def get_change(client, dashboard):
    response = client.get(dashboard)
    assert response.status_code == 200, response.text
    changes = response.json()["changes"]
    assert len(changes) == 1
    return changes[0]


@pytest.mark.parametrize("decision", ["approved", "rejected"])
def test_complete_workflow_and_replay(setup, decision):
    settings, _ = setup
    with TestClient(create_app(settings)) as client:
        dashboard, page_id = create_page(client)
        page = f"/api/pages/{page_id}"
        assert client.post(page + "/sync").status_code == 409
        post_ok(client, page + "/register", 1)
        post_ok(client, page + "/register", 0)
        post_ok(client, page + "/sync", 1)
        post_ok(client, page + "/sync", 0)
        change = get_change(client, dashboard)
        analyze = f"/api/changes/{change['id']}/analyze"
        post_ok(client, analyze, 1)
        post_ok(client, analyze, 0)
        analysis = get_change(client, dashboard)["analysis"]
        assert analysis["result"]["category"] == "pricing"
        assert analysis["result"]["observed_facts"] == change["evidence"]
        for fact in analysis["result"]["observed_facts"]:
            snapshot = client.get(f"/api/snapshots/{fact['snapshot_id']}").json()
            assert fact["quote"] in snapshot["text"]
        propose = f"/api/analyses/{analysis['id']}/propose"
        post_ok(client, propose, 1)
        post_ok(client, propose, 0)
        proposal = get_change(client, dashboard)["proposal"]
        assert proposal["status"] == "pending"
        assert proposal["decided_at"] is None
        route = f"/api/proposals/{proposal['id']}/decision"
        first_decision = client.post(route, json={"decision": decision}).json()
        assert first_decision["status"] == decision
        assert first_decision["decided_at"]
        assert client.post(route, json={"decision": decision}).json() == first_decision
        opposite = "approved" if decision == "rejected" else "rejected"
        assert client.post(route, json={"decision": opposite}).status_code == 409

    with TestClient(create_app(settings)) as reopened:
        assert get_change(reopened, dashboard)["proposal"]["status"] == decision


class InvalidThenValidAnalyst(MockAnalyst):
    def __init__(self):
        self.calls = 0

    def interpret(self, evidence):
        self.calls += 1
        result = super().interpret(evidence)
        if self.calls == 1:
            return result.model_copy(update={"evidence_references": ["fabricated"]})
        return result


def test_invalid_evidence_persists_failure_and_retry_recovers(setup):
    settings, _ = setup
    with TestClient(create_app(settings, analyst=InvalidThenValidAnalyst())) as client:
        dashboard, page_id = create_page(client)
        post_ok(client, f"/api/pages/{page_id}/register", 1)
        post_ok(client, f"/api/pages/{page_id}/sync", 1)
        change = get_change(client, dashboard)
        analyze = f"/api/changes/{change['id']}/analyze"
        assert client.post(analyze).status_code == 502
        assert get_change(client, dashboard)["analysis"] is None
        failed = next(
            run for run in client.get(dashboard).json()["runs"] if run["operation"] == "analyze"
        )
        assert (failed["status"], failed["attempts"]) == ("failed", 1)
        post_ok(client, analyze, 1)


def test_lease_prevents_overlap_and_expired_run_recovers(setup):
    settings, sessions = setup
    with TestClient(create_app(settings, monitor=MockMonitor())) as client:
        dashboard, page_id = create_page(client)
        key = (page_id, "register")
        with sessions.begin() as session:
            session.add(
                WorkflowRun(
                    entity_id=page_id,
                    operation="register",
                    status="running",
                    attempts=1,
                    lease_until=int(time()) + 60,
                )
            )
        route = f"/api/pages/{page_id}/register"
        assert client.post(route).status_code == 409
        with sessions.begin() as session:
            session.get(WorkflowRun, key).lease_until = 0
        post_ok(client, route, 1)
        run = client.get(dashboard).json()["runs"][0]
        assert (run["status"], run["attempts"]) == ("succeeded", 2)
