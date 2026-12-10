from concurrent.futures import ThreadPoolExecutor
from time import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from scoutsignal.adapters import MockAnalyst, MockMonitor
from scoutsignal.api import create_app
from scoutsignal.auth import COOKIE, digest
from scoutsignal.config import Settings
from scoutsignal.models import MonitoredPage, MonitoringExecution, UserSession, WorkspaceMembership
from scoutsignal.scheduling import claim, finish
from scoutsignal.worker import run_job
from scoutsignal.workflows import Workflows
from tests.test_workflow import create_page, get_change
from tests.test_workflow import setup as setup

PASSWORD = "a long fixture password"


def register(client):
    email = uuid4().hex + "@example.test"
    result = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "workspace_name": "Test workspace",
        },
    )
    assert result.status_code == 201, result.text
    me = client.get("/api/auth/me").json()
    client.headers["x-csrf-token"] = me["csrf"]
    assert me["role"] == "owner"
    return email, me


def test_authentication_lifecycle(setup):
    settings, sessions = setup
    settings = settings.model_copy(update={"auth_mode": "authenticated"})
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/brands").status_code == 401
        email, _ = register(client)
        assert (
            client.post(
                "/api/auth/register",
                json={
                    "email": email.upper(),
                    "password": PASSWORD,
                    "workspace_name": "Duplicate",
                },
            ).status_code
            == 409
        )
        assert (
            client.post(
                "/api/auth/login",
                json={
                    "email": email,
                    "password": "an incorrect password",
                },
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/brands", json={"name": "Blocked"}, headers={"x-csrf-token": "invalid"}
            ).status_code
            == 403
        )
        token = client.cookies[COOKIE]
        assert client.post("/api/auth/logout").status_code == 200
        with sessions() as session:
            assert session.get(UserSession, digest(token)) is None
        client.cookies.set(COOKIE, token)
        assert client.get("/api/auth/me").status_code == 401
        client.cookies.clear()
        login = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
        assert login.status_code == 200
        assert "HttpOnly" in login.headers["set-cookie"]
        with sessions.begin() as session:
            session.get(UserSession, digest(client.cookies[COOKIE])).expires_at = int(time()) - 1
        assert client.get("/api/auth/me").status_code == 401


def test_workspace_isolation_and_review_audit(setup):
    settings, sessions = setup
    settings = settings.model_copy(update={"auth_mode": "authenticated"})
    with TestClient(create_app(settings)) as owner, TestClient(create_app(settings)) as outsider:
        email, me = register(owner)
        register(outsider)
        dashboard, page_id = create_page(owner)
        assert owner.put("/api/workspace", json={"name": "Renamed"}).status_code == 200
        assert owner.get("/api/auth/me").json()["workspace_name"] == "Renamed"
        assert outsider.get(dashboard).status_code == 404
        assert outsider.get("/api/brands").json() == []
        assert outsider.get(f"/api/pages/{page_id}/executions").status_code == 404
        for action in ("register", "sync"):
            assert owner.post(f"/api/pages/{page_id}/{action}").status_code == 200
        change = get_change(owner, dashboard)
        assert (
            outsider.get(f"/api/snapshots/{change['evidence'][0]['snapshot_id']}").status_code
            == 404
        )
        assert outsider.post(f"/api/changes/{change['id']}/analyze").status_code == 404
        assert owner.post(f"/api/changes/{change['id']}/analyze").status_code == 200
        analysis_id = get_change(owner, dashboard)["analysis"]["id"]
        assert outsider.post(f"/api/analyses/{analysis_id}/propose").status_code == 404
        assert owner.post(f"/api/analyses/{analysis_id}/propose").status_code == 200
        proposal = get_change(owner, dashboard)["proposal"]
        decision = f"/api/proposals/{proposal['id']}/decision"
        payload = {"decision": "approved", "comment": "Reviewed the evidence."}
        assert outsider.post(decision, json=payload).status_code == 404
        for role in ("viewer", "reviewer"):
            with sessions.begin() as session:
                session.get(WorkspaceMembership, (me["workspace_id"], me["user_id"])).role = role
            assert owner.get(dashboard).status_code == 200
            assert owner.post("/api/brands", json={"name": "Restricted"}).status_code == 403
            assert owner.put("/api/workspace", json={"name": "Restricted"}).status_code == 403
            if role == "viewer":
                assert owner.post(decision, json=payload).status_code == 403
                assert owner.post(f"/api/pages/{page_id}/executions", json={}).status_code == 403
        approved = owner.post(decision, json=payload)
        assert approved.status_code == 200
        assert approved.json()["audit"]["reviewer"] == email
        assert approved.json()["audit"]["comment"] == payload["comment"]
        assert owner.post(decision, json={**payload, "comment": "Replay"}).json() == approved.json()


def test_due_claim_retry_recovery_and_manual_execution(setup):
    settings, sessions = setup
    with TestClient(create_app(settings)) as client:
        dashboard, page_id = create_page(client)
        route = f"/api/pages/{page_id}"
        assert client.post(route + "/register").status_code == 200
        assert (
            client.put(
                route + "/schedule",
                json={
                    "monitoring_enabled": True,
                    "interval_minutes": 16,
                },
            ).status_code
            == 422
        )
        assert (
            client.put(
                route + "/schedule",
                json={
                    "monitoring_enabled": True,
                    "interval_minutes": 15,
                },
            ).status_code
            == 200
        )
        with sessions.begin() as session:
            session.get(MonitoredPage, page_id).next_check = int(time()) - 1
        with ThreadPoolExecutor(max_workers=2) as executor:
            jobs = list(executor.map(lambda _: claim(sessions, 60, 3), range(2)))
        [job] = [item for item in jobs if item is not None]
        assert job[1] == page_id
        assert claim(sessions, 60, 3) is None
        finish(sessions, job, "workflow: temporary failure", True, 3)
        assert claim(sessions, 60, 3) is None
        with sessions.begin() as session:
            session.get(MonitoringExecution, job[0]).retry_at = int(time()) - 1
        retry = claim(sessions, 60, 3)
        assert retry == (job[0], page_id, 2)
        with sessions.begin() as session:
            session.get(MonitoredPage, page_id).lease_until = int(time()) - 1
        recovered = claim(sessions, 60, 3)
        assert recovered == (job[0], page_id, 3)
        finish(sessions, retry, None, False, 3)
        assert client.get(route + "/executions").json()[0]["status"] == "running"
        finish(sessions, recovered, "workflow: final failure", True, 3)
        assert client.get(route + "/executions").json()[0]["status"] == "failed"
        requeued = client.post(route + f"/executions/{job[0]}/retry")
        assert requeued.status_code == 202
        retry_job = claim(sessions, 60, 3)
        assert retry_job[0] == requeued.json()["id"]
        workflows = Workflows(sessions, MockMonitor(), MockAnalyst())
        workflows.monitor_page(page_id, retry_job[0])
        workflows.monitor_page(page_id, retry_job[0])
        finish(sessions, retry_job, None, False, 3)
        assert get_change(client, dashboard)["analysis"]
        assert (
            client.put(
                route + "/schedule",
                json={
                    "monitoring_enabled": False,
                    "interval_minutes": 15,
                },
            ).status_code
            == 200
        )
        assert client.get(dashboard).json()["pages"][0]["next_check"] is None
        manual = client.post(route + "/executions")
        assert manual.status_code == 202
        assert client.post(route + "/executions").status_code == 409
        manual_job = claim(sessions, 60, 3)
        assert manual_job[0] == manual.json()["id"]
        finish(sessions, manual_job, None, False, 3)
        assert claim(sessions, 60, 3) is None

        assert (
            client.put(
                route + "/schedule",
                json={
                    "monitoring_enabled": True,
                    "interval_minutes": 30,
                },
            ).status_code
            == 200
        )
        with sessions.begin() as session:
            session.get(MonitoredPage, page_id).next_check = int(time()) - 1
        scheduled = claim(sessions, 60, 3)
        error, retryable = run_job(settings, page_id, scheduled[0])
        assert error is None
        finish(sessions, scheduled, error, retryable, 3)
        with sessions() as session:
            execution = session.get(MonitoringExecution, scheduled[0])
            assert execution.trigger == "scheduled"
            assert execution.status == "succeeded"
            assert session.get(MonitoredPage, page_id).next_check > int(time())


def test_production_rejects_demo():
    with pytest.raises(ValueError, match="Production requires authenticated mode"):
        Settings(environment="production", auth_mode="demo")
