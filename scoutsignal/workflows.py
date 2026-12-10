import logging
from collections.abc import Callable
from datetime import UTC, datetime
from time import perf_counter, time

from sqlalchemy import func, select, update

from scoutsignal.domain import (
    Analyst,
    Evidence,
    Monitor,
    Operation,
    WorkflowError,
    extract_evidence,
    ground_analysis,
    verify_quotes,
)
from scoutsignal.models import (
    Analysis,
    ChangeEvent,
    ClientBrand,
    Competitor,
    ExperimentProposal,
    MonitoredPage,
    MonitoringExecution,
    PageSnapshot,
    ResearchExecution,
    new_id,
)
from scoutsignal.repositories import Repository
from scoutsignal.research_providers import ResearchProvider, Usage
from scoutsignal.research_quality import contextual_evidence

logger = logging.getLogger(__name__)


class Workflows:
    def __init__(
        self, sessions, monitor: Monitor, analyst: Analyst, settings=None, workspace_id=None
    ):
        self.sessions = sessions
        self.monitor = monitor
        self.analyst = analyst
        self.settings = settings
        self.workspace_id = workspace_id

    def execute(
        self,
        entity_id: str,
        operation: Operation,
        model: type,
        action: Callable,
        repeat: bool = False,
        prepare=None,
        on_failure=None,
    ) -> int:
        with self.sessions.begin() as session:
            repo = Repository(session, self.workspace_id)
            entity = repo.require(model, entity_id)
            attempt = repo.claim(entity_id, operation, repeat)
            context = prepare(repo, entity, attempt) if prepare and attempt is not None else None
        if attempt is None:
            return 0
        try:
            with self.sessions.begin() as session:
                repo = Repository(session, self.workspace_id)
                entity = repo.require(model, entity_id)
                count = action(repo, entity, context) if prepare else action(repo, entity)
                repo.finish(entity_id, operation, attempt, None)
            return count
        except Exception as error:
            message = (
                str(error)
                if isinstance(error, WorkflowError)
                else "Action failed. Retry the operation."
            )
            try:
                with self.sessions.begin() as session:
                    if on_failure:
                        on_failure(session, context, message)
                    Repository(session, self.workspace_id).finish(
                        entity_id, operation, attempt, message
                    )
            except Exception:
                logger.exception("Could not record workflow failure")
            raise

    def register(self, page_id: str) -> int:
        def action(_repo: Repository, page: MonitoredPage) -> int:
            if page.watch_id:
                return 0
            page.watch_id = self.monitor.register(page.id, page.url)
            page.monitor_source = self.monitor.source
            return 1

        return self.execute(page_id, "register", MonitoredPage, action)

    def sync(self, page_id: str, execution_id: str | None = None) -> int:
        def action(repo: Repository, page: MonitoredPage) -> int:
            if not page.watch_id:
                raise WorkflowError("Register the page before retrieving changes.")
            if page.monitor_source != self.monitor.source:
                raise WorkflowError("This page was registered with a different monitoring mode.")
            previous = repo.latest_snapshot(page.id)
            items = self.monitor.snapshots(page.watch_id, previous.timestamp if previous else -1)
            count = 0
            for item in items:
                snapshot = PageSnapshot(
                    id=new_id(), page_id=page.id, timestamp=item.timestamp, text=item.text
                )
                repo.add(snapshot)
                if previous:
                    evidence = extract_evidence(
                        previous.id, previous.text, snapshot.id, snapshot.text
                    )
                    if evidence:
                        repo.add(
                            ChangeEvent(
                                page_id=page.id,
                                before_snapshot=previous,
                                after_snapshot=snapshot,
                                timestamp=item.timestamp,
                                evidence=[entry.model_dump() for entry in evidence],
                            )
                        )
                        count += 1
                previous = snapshot
            if execution_id:
                repo.session.execute(
                    update(MonitoringExecution)
                    .where(MonitoringExecution.id == execution_id)
                    .values(retrieved=True)
                )
            return count

        return self.execute(page_id, "sync", MonitoredPage, action, repeat=True)

    def monitor_page(self, page_id: str, execution_id: str) -> None:
        with self.sessions() as session:
            retrieved = session.get(MonitoringExecution, execution_id).retrieved
        if not retrieved:
            self.sync(page_id, execution_id)
        with self.sessions() as session:
            changes = list(
                session.scalars(
                    select(ChangeEvent.id)
                    .outerjoin(Analysis, Analysis.change_id == ChangeEvent.id)
                    .where(ChangeEvent.page_id == page_id, Analysis.id.is_(None))
                    .order_by(ChangeEvent.timestamp)
                )
            )
        for change_id in changes:
            self.analyze(change_id)

    def analyze(self, change_id: str, repeat: bool = False) -> int:
        usage = Usage()
        started = perf_counter()
        provider = getattr(self.analyst, "provider", "mock")
        model = getattr(self.analyst, "model", "deterministic")
        prompt = getattr(self.analyst, "prompt_version", "legacy-v1")

        def prepare(repo, change, attempt):
            workspace = repo.session.scalar(
                select(ClientBrand.workspace_id)
                .join(Competitor, Competitor.brand_id == ClientBrand.id)
                .join(MonitoredPage, MonitoredPage.competitor_id == Competitor.id)
                .where(MonitoredPage.id == change.page_id)
            )
            budget = self.settings.llm_monthly_workspace_budget_usd if self.settings else None
            if budget is not None and provider not in ("mock", "ollama"):
                month = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
                spent = (
                    repo.session.scalar(
                        select(func.sum(ResearchExecution.estimated_cost_usd)).where(
                            ResearchExecution.workspace_id == workspace,
                            ResearchExecution.started_at >= int(month.timestamp()),
                        )
                    )
                    or 0
                )
                if spent >= budget:
                    raise WorkflowError("Workspace monthly AI budget reached.", 409)
            repo.session.execute(
                update(ResearchExecution)
                .where(
                    ResearchExecution.change_id == change.id,
                    ResearchExecution.status == "running",
                )
                .values(status="failed", error="Analysis was interrupted before completion.")
            )
            run = ResearchExecution(
                id=new_id(),
                change_id=change.id,
                workspace_id=workspace,
                attempt=attempt,
                before_id=change.before_id,
                after_id=change.after_id,
                provider=provider,
                model=model,
                prompt_version=prompt,
                started_at=int(time()),
                status="running",
            )
            repo.add(run)
            return run.id

        def record(run, error=None):
            run.status = "failed" if error else "succeeded"
            run.error = error
            run.duration_ms = int((perf_counter() - started) * 1000)
            run.retries = usage.retries
            run.input_tokens = usage.input_tokens
            run.output_tokens = usage.output_tokens
            if provider == "ollama":
                run.estimated_cost_usd = 0
            elif (
                self.settings and usage.input_tokens is not None and usage.output_tokens is not None
            ):
                input_price = self.settings.llm_input_usd_per_million
                output_price = self.settings.llm_output_usd_per_million
                if input_price is not None and output_price is not None:
                    run.estimated_cost_usd = (
                        usage.input_tokens * input_price + usage.output_tokens * output_price
                    ) / 1_000_000

        def action(repo: Repository, change: ChangeEvent, run_id: str) -> int:
            evidence = [Evidence.model_validate(item) for item in change.evidence]
            before, after = change.before_snapshot, change.after_snapshot
            page = repo.require(MonitoredPage, change.page_id)
            if before.page_id != page.id or after.page_id != page.id:
                raise WorkflowError("Snapshots do not belong to this monitored page.", 502)
            snapshots = {before.id: before.text, after.id: after.text}
            experiment = getattr(self.analyst, "experiment", None)
            experimental = getattr(self.analyst, "arm", "legacy") != "legacy"
            if experiment and experiment.citations:
                evidence += contextual_evidence(before.text, after.text, after.id)
            quotes = verify_quotes(
                evidence,
                snapshots,
                before.id,
                after.id,
                page.url,
            )
            context = {"snapshots": snapshots} if experimental else {}
            interpretation = (
                self.analyst.interpret(evidence, usage, **context)
                if isinstance(self.analyst, ResearchProvider)
                else self.analyst.interpret(evidence)
            )
            result = ground_analysis(
                interpretation,
                evidence,
                quotes,
                claim_evidence=bool(experiment and experiment.claims),
                decision_reason=usage.decision_reason,
            )
            analysis = Analysis(id=new_id(), change_id=change.id, result=result.model_dump())
            repo.add(analysis)
            repo.session.flush()
            run = repo.session.get(ResearchExecution, run_id)
            run.analysis_id = analysis.id
            record(run)
            return 1

        def failure(session, run_id, error):
            record(session.get(ResearchExecution, run_id), error)

        return self.execute(change_id, "analyze", ChangeEvent, action, repeat, prepare, failure)

    def propose(self, analysis_id: str) -> int:
        def action(repo: Repository, analysis: Analysis) -> int:
            if repo.proposal_for(analysis.id):
                return 0
            repo.add(
                ExperimentProposal(
                    analysis_id=analysis.id,
                    experiment=analysis.result["suggested_marketing_experiment"],
                )
            )
            return 1

        return self.execute(analysis_id, "propose", Analysis, action)
