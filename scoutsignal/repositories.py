from time import time
from typing import TypeVar

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from scoutsignal.domain import Decision, Operation, WorkflowError
from scoutsignal.models import (
    Analysis,
    ApprovalAudit,
    Base,
    ChangeEvent,
    ClientBrand,
    Competitor,
    ExperimentProposal,
    MonitoredPage,
    PageSnapshot,
    ResearchExecution,
    User,
    WorkflowRun,
)

Entity = TypeVar("Entity", bound=Base)


class Repository:
    def __init__(self, session: Session, workspace_id: str | None = None):
        self.session = session
        self.workspace_id = workspace_id

    def scoped(self, model):
        query = select(model)
        if self.workspace_id is None:
            return query
        parents = {
            Competitor: (ClientBrand, Competitor.brand_id),
            MonitoredPage: (Competitor, MonitoredPage.competitor_id),
            PageSnapshot: (MonitoredPage, PageSnapshot.page_id),
            ChangeEvent: (MonitoredPage, ChangeEvent.page_id),
            Analysis: (ChangeEvent, Analysis.change_id),
            ExperimentProposal: (Analysis, ExperimentProposal.analysis_id),
        }
        while model is not ClientBrand:
            parent, key = parents[model]
            query = query.join(parent, key == parent.id)
            model = parent
        return query.where(ClientBrand.workspace_id == self.workspace_id)

    def require(self, model: type[Entity], entity_id: str) -> Entity:
        entity = self.session.scalar(self.scoped(model).where(model.id == entity_id))
        if entity is None:
            raise WorkflowError("Record not found.", 404)
        return entity

    def add(self, *entities: Base) -> None:
        self.session.add_all(entities)

    def latest_snapshot(self, page_id: str) -> PageSnapshot | None:
        return self.session.scalar(
            select(PageSnapshot)
            .where(PageSnapshot.page_id == page_id)
            .order_by(PageSnapshot.timestamp.desc())
            .limit(1)
        )

    def analysis_for(self, change_id: str) -> Analysis | None:
        return self.session.scalar(select(Analysis).where(Analysis.change_id == change_id).limit(1))

    def proposal_for(self, analysis_id: str) -> ExperimentProposal | None:
        return self.session.scalar(
            select(ExperimentProposal).where(ExperimentProposal.analysis_id == analysis_id)
        )

    def decide(
        self, proposal_id: str, decision: Decision, user_id: str | None, comment: str | None
    ) -> ExperimentProposal:
        self.require(ExperimentProposal, proposal_id)
        now = int(time())
        changed = self.session.execute(
            update(ExperimentProposal)
            .where(ExperimentProposal.id == proposal_id, ExperimentProposal.status == "pending")
            .values(status=decision, decided_at=now)
        )
        if changed.rowcount:
            self.add(
                ApprovalAudit(
                    proposal_id=proposal_id,
                    workspace_id=self.workspace_id,
                    user_id=user_id,
                    previous_status="pending",
                    new_status=decision,
                    timestamp=now,
                    comment=comment,
                )
            )
        proposal = self.require(ExperimentProposal, proposal_id)
        if proposal.status != decision:
            raise WorkflowError("This proposal already has a different final decision.")
        return proposal

    def audit(self, proposal_id: str):
        return self.session.execute(
            select(ApprovalAudit, User.email)
            .outerjoin(User, User.id == ApprovalAudit.user_id)
            .where(
                ApprovalAudit.proposal_id == proposal_id,
                ApprovalAudit.workspace_id == self.workspace_id,
            )
        ).one_or_none()

    def brands(self) -> list[ClientBrand]:
        return list(self.session.scalars(self.scoped(ClientBrand).order_by(ClientBrand.name)))

    def pages_for_brand(self, brand_id: str):
        return self.session.execute(
            select(Competitor, MonitoredPage)
            .join(MonitoredPage, MonitoredPage.competitor_id == Competitor.id)
            .where(Competitor.brand_id == brand_id)
            .order_by(Competitor.name)
        ).all()

    def changes_for_brand(self, brand_id: str):
        latest = (
            select(Analysis.id)
            .outerjoin(ResearchExecution, ResearchExecution.analysis_id == Analysis.id)
            .where(Analysis.change_id == ChangeEvent.id)
            .order_by(ResearchExecution.attempt.desc().nulls_last(), Analysis.id)
            .correlate(ChangeEvent)
            .limit(1)
            .scalar_subquery()
        )
        return self.session.execute(
            select(ChangeEvent, Analysis, ExperimentProposal)
            .join(MonitoredPage, ChangeEvent.page_id == MonitoredPage.id)
            .join(Competitor, MonitoredPage.competitor_id == Competitor.id)
            .outerjoin(Analysis, Analysis.id == latest)
            .outerjoin(ExperimentProposal, ExperimentProposal.analysis_id == Analysis.id)
            .where(Competitor.brand_id == brand_id)
            .order_by(ChangeEvent.timestamp.desc(), ChangeEvent.id)
        ).all()

    def runs_for(self, entity_ids: list[str]):
        return self.session.scalars(
            select(WorkflowRun).where(WorkflowRun.entity_id.in_(entity_ids))
        ).all()

    def claim(self, entity_id: str, operation: Operation, repeat: bool) -> int | None:
        now = int(time())
        predicate = (
            WorkflowRun.status.in_(["failed", "succeeded"])
            if repeat
            else WorkflowRun.status == "failed"
        )
        attempt = self.session.scalar(
            update(WorkflowRun)
            .where(
                WorkflowRun.entity_id == entity_id,
                WorkflowRun.operation == operation,
                or_(predicate, WorkflowRun.status == "running"),
                or_(WorkflowRun.status != "running", WorkflowRun.lease_until <= now),
            )
            .values(
                status="running",
                attempts=WorkflowRun.attempts + 1,
                lease_until=now + 300,
                error=None,
            )
            .returning(WorkflowRun.attempts)
        )
        if attempt is not None:
            return attempt
        existing = self.session.get(WorkflowRun, (entity_id, operation))
        if existing is not None:
            if existing.status == "succeeded" and not repeat:
                return None
            raise WorkflowError(
                "This action is already running. Refresh or retry after the lease expires."
            )
        try:
            with self.session.begin_nested():
                self.add(
                    WorkflowRun(
                        entity_id=entity_id,
                        operation=operation,
                        status="running",
                        attempts=1,
                        lease_until=now + 300,
                    )
                )
                self.session.flush()
        except IntegrityError as error:
            raise WorkflowError(
                "This action was started concurrently. Refresh and retry."
            ) from error
        return 1

    def finish(self, entity_id: str, operation: Operation, attempt: int, error: str | None) -> None:
        with self.session.no_autoflush:
            result = self.session.execute(
                update(WorkflowRun)
                .where(
                    WorkflowRun.entity_id == entity_id,
                    WorkflowRun.operation == operation,
                    WorkflowRun.attempts == attempt,
                    WorkflowRun.status == "running",
                )
                .values(status="failed" if error else "succeeded", error=error, lease_until=0)
            )
        if not result.rowcount:
            raise WorkflowError("A later attempt took over this action.")
