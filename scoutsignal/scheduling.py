"""Database-backed monitoring cycles shared by the API and worker."""

from time import time

from sqlalchemy import and_, or_, select, update

from scoutsignal.domain import WorkflowError
from scoutsignal.models import (
    DEMO_WORKSPACE,
    ClientBrand,
    Competitor,
    MonitoredPage,
    MonitoringExecution,
    new_id,
)


def enqueue(session, page, trigger="manual"):
    now = int(time())
    execution_id = new_id()
    claimed = session.execute(
        update(MonitoredPage)
        .where(MonitoredPage.id == page.id, MonitoredPage.active_execution.is_(None))
        .values(active_execution=execution_id, lease_until=0)
    )
    if not claimed.rowcount:
        raise WorkflowError("A monitoring execution is already queued or active.")
    execution = MonitoringExecution(
        id=execution_id, page_id=page.id, trigger=trigger, status="queued", scheduled_at=now
    )
    session.add(execution)
    return execution


def claim(sessions, lease_seconds, max_attempts, auth_mode=None):
    now = int(time())
    due = and_(
        MonitoredPage.active_execution.is_(None),
        MonitoredPage.monitoring_enabled.is_(True),
        MonitoredPage.next_check <= now,
        MonitoredPage.watch_id.is_not(None),
    )
    ready = and_(
        MonitoredPage.lease_until <= now,
        or_(
            MonitoringExecution.status.in_(["queued", "running"]),
            and_(MonitoringExecution.status == "retrying", MonitoringExecution.retry_at <= now),
        ),
    )
    with sessions.begin() as session:
        query = (
            select(MonitoredPage, MonitoringExecution)
            .outerjoin(
                MonitoringExecution, MonitoringExecution.id == MonitoredPage.active_execution
            )
            .where(or_(due, ready))
            .order_by(MonitoredPage.last_attempt.asc().nulls_first(), MonitoredPage.id)
            .limit(1)
        )
        if auth_mode is not None:
            query = (
                query.join(Competitor, Competitor.id == MonitoredPage.competitor_id)
                .join(ClientBrand, ClientBrand.id == Competitor.brand_id)
                .where(
                    ClientBrand.workspace_id == DEMO_WORKSPACE
                    if auth_mode == "demo"
                    else ClientBrand.workspace_id != DEMO_WORKSPACE
                )
            )
        if session.bind.dialect.name == "postgresql":
            query = query.with_for_update(of=MonitoredPage, skip_locked=True)
        row = session.execute(query).one_or_none()
        if not row:
            return None
        page, execution = row
        execution_id = execution.id if execution else new_id()
        predicate = (
            and_(
                MonitoredPage.active_execution == execution_id,
                MonitoredPage.lease_until == page.lease_until,
                select(MonitoringExecution.id)
                .where(
                    MonitoringExecution.id == execution_id,
                    MonitoringExecution.attempts == execution.attempts,
                    MonitoringExecution.status == execution.status,
                )
                .exists(),
            )
            if execution
            else due
        )
        matched = session.execute(
            update(MonitoredPage)
            .where(MonitoredPage.id == page.id, predicate)
            .values(
                active_execution=execution_id, lease_until=now + lease_seconds, last_attempt=now
            )
        )
        if not matched.rowcount:
            return None
        if execution is None:
            execution = MonitoringExecution(
                id=execution_id,
                page_id=page.id,
                trigger="scheduled",
                status="queued",
                scheduled_at=page.next_check,
                attempts=0,
            )
            session.add(execution)
        if execution.attempts >= max_attempts:
            complete(page, execution, "failed", "interrupted: execution lease expired", now)
            return None
        if execution.status == "running":
            # The cycle lease outlasts the subprocess and any operation leases it acquired.
            execution.error = "interrupted: previous execution lease expired"
        execution.attempts += 1
        execution.status = "running"
        execution.started_at = now
        execution.retry_at = None
        return execution_id, page.id, execution.attempts


def complete(page, execution, status, error, now):
    execution.status = status
    execution.error = error
    execution.finished_at = now
    execution.retry_at = None
    page.active_execution = None
    page.lease_until = 0
    if status == "succeeded":
        page.last_success = now
    if page.monitoring_enabled:
        page.next_check = now + page.interval_minutes * 60


def finish(sessions, job, error, retryable, max_attempts):
    execution_id, page_id, attempt = job
    now = int(time())
    with sessions.begin() as session:
        # Acquire the database write lock and fence out an older worker.
        matched = session.execute(
            update(MonitoredPage)
            .where(
                MonitoredPage.id == page_id,
                MonitoredPage.active_execution == execution_id,
                MonitoredPage.lease_until > now,
                select(MonitoringExecution.id)
                .where(
                    MonitoringExecution.id == execution_id,
                    MonitoringExecution.attempts == attempt,
                    MonitoringExecution.status == "running",
                )
                .exists(),
            )
            .values(lease_until=0)
        )
        if not matched.rowcount:
            return
        page = session.get(MonitoredPage, page_id)
        execution = session.get(MonitoringExecution, execution_id)
        if retryable and attempt < max_attempts:
            execution.status = "retrying"
            execution.error = error
            delay = min(3600, 30 * 2 ** min(attempt - 1, 7))
            if error.startswith(("timeout:", "interrupted:")):
                delay = max(delay, 300)
            execution.retry_at = now + delay
        else:
            complete(page, execution, "failed" if error else "succeeded", error, now)
