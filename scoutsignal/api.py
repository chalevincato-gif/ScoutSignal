from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import time
from typing import Annotated, Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from scoutsignal.adapters import (
    ChangeDetectionMonitor,
    MockMonitor,
    MockResearch,
)
from scoutsignal.auth import Principal, install_auth
from scoutsignal.config import Settings
from scoutsignal.database import make_engine, make_sessions
from scoutsignal.domain import (
    AnalysisResult,
    Decision,
    Evidence,
    Experiment,
    Operation,
    WorkflowError,
)
from scoutsignal.evaluation_api import install_evaluation_routes
from scoutsignal.models import (
    DEMO_WORKSPACE,
    Analysis,
    ChangeEvent,
    ClientBrand,
    Competitor,
    MonitoredPage,
    MonitoringExecution,
    PageSnapshot,
    ResearchExecution,
    Workspace,
)
from scoutsignal.repositories import Repository
from scoutsignal.research_providers import build_ollama
from scoutsignal.scheduling import enqueue
from scoutsignal.workflows import Workflows

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BrandInput(Input):
    name: Name


class CompetitorInput(BrandInput):
    url: HttpUrl

    @field_validator("url")
    @classmethod
    def validate_url(cls, url: HttpUrl) -> HttpUrl:
        if url.username or url.password or url.fragment is not None:
            raise ValueError("Enter a website URL without credentials or a fragment.")
        return url


class DecisionInput(Input):
    decision: Decision
    comment: str | None = Field(default=None, max_length=2000)


class BrandView(BrandInput):
    model_config = ConfigDict(from_attributes=True)
    id: str


class RunView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    entity_id: str
    operation: Operation
    status: Literal["running", "succeeded", "failed"]
    attempts: int
    lease_until: int
    error: str | None


class ScheduleInput(Input):
    monitoring_enabled: bool
    interval_minutes: Literal[15, 30, 60, 360, 720, 1440]


class ExecutionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    trigger: str
    status: str
    scheduled_at: int
    started_at: int | None
    finished_at: int | None
    retry_at: int | None
    attempts: int
    error: str | None


class PageView(BaseModel):
    id: str
    competitor_name: str
    url: str
    monitor_source: str | None
    watch_id: str | None
    monitoring_enabled: bool
    interval_minutes: int
    next_check: int | None
    last_success: int | None
    last_attempt: int | None


class AuditView(BaseModel):
    user_id: str | None
    reviewer: str | None
    workspace_id: str
    previous_status: str
    new_status: str
    timestamp: int
    comment: str | None


class ProposalView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    experiment: Experiment
    status: Literal["pending", "approved", "rejected"]
    decided_at: int | None
    audit: AuditView | None = None


class AnalysisView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    result: AnalysisResult


class ResearchExecutionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    provider: str
    model: str
    prompt_version: str
    before_id: str
    after_id: str
    started_at: int
    duration_ms: int | None
    input_tokens: int | None
    output_tokens: int | None
    retries: int
    status: str
    error: str | None
    estimated_cost_usd: float | None


class ResearchHistoryItem(BaseModel):
    analysis: AnalysisView | None
    execution: ResearchExecutionView | None
    proposal: ProposalView | None


class UsageView(BaseModel):
    month: str
    executions: int
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float | None
    priced_executions: int
    monthly_budget_usd: float | None


class ChangeView(BaseModel):
    id: str
    page_id: str
    timestamp: int
    evidence: list[Evidence]
    analysis: AnalysisView | None
    proposal: ProposalView | None


class Dashboard(BaseModel):
    pages: list[PageView]
    changes: list[ChangeView]
    runs: list[RunView]


class ActionResult(BaseModel):
    count: int


class SnapshotView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    page_id: str
    timestamp: int
    text: str


class StatusView(BaseModel):
    auth_mode: str
    monitor_mode: str
    llm_mode: str


def page_view(competitor: Competitor, page: MonitoredPage) -> PageView:
    return PageView(
        id=page.id,
        competitor_name=competitor.name,
        url=page.url,
        monitor_source=page.monitor_source,
        watch_id=page.watch_id,
        monitoring_enabled=page.monitoring_enabled,
        interval_minutes=page.interval_minutes,
        next_check=page.next_check,
        last_success=page.last_success,
        last_attempt=page.last_attempt,
    )


def build_providers(settings, monitor=None, analyst=None):
    clients = []
    if monitor is None:
        monitor = MockMonitor()
        if settings.monitor_mode == "changedetection":
            client = httpx.Client(
                base_url=settings.changedetection_url.rstrip("/") + "/api/v1/",
                headers={"x-api-key": settings.changedetection_api_key},
                timeout=12,
            )
            clients.append(client)
            monitor = ChangeDetectionMonitor(client, settings.changedetection_browser)
    if analyst is None:
        analyst = MockResearch()
        if settings.llm_mode == "ollama":
            analyst = build_ollama(settings)
            clients.append(analyst.client)
        elif settings.llm_mode != "mock":
            raise ValueError("ScoutSignal runs only mock or local Ollama inference.")
    return monitor, analyst, clients


def create_app(settings: Settings | None = None, monitor=None, analyst=None) -> FastAPI:
    settings = settings or Settings()
    engine = make_engine(settings.database_url)
    sessions = make_sessions(engine)
    monitor, analyst, clients = build_providers(settings, monitor, analyst)

    def workflows(principal):
        return Workflows(sessions, monitor, analyst, settings, principal.workspace_id)

    @asynccontextmanager
    async def lifespan(_app):
        if settings.auth_mode == "demo":
            with sessions.begin() as session:
                if session.get(Workspace, DEMO_WORKSPACE) is None:
                    session.add(Workspace(id=DEMO_WORKSPACE, name="Demo workspace"))
        yield
        for client in clients:
            client.close()
        engine.dispose()

    app = FastAPI(title="ScoutSignal", version="0.3.5", lifespan=lifespan)

    authenticated = install_auth(app, sessions, settings)

    def authorize(principal, *roles):
        if principal.role not in roles:
            raise HTTPException(403, "Your workspace role does not permit this action.")

    def proposal_view(repo, proposal):
        view = ProposalView.model_validate(proposal)
        row = repo.audit(proposal.id)
        if row:
            audit, reviewer = row
            view.audit = AuditView(
                reviewer=reviewer,
                **{key: getattr(audit, key) for key in AuditView.model_fields if key != "reviewer"},
            )
        return view

    @app.get("/api/health")
    def health():
        with sessions() as session:
            session.execute(select(Workspace.id).limit(1))
        return {"status": "ok"}

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, error: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={
                "detail": [
                    {key: item[key] for key in ("loc", "msg", "type")} for item in error.errors()
                ]
            },
        )

    @app.exception_handler(WorkflowError)
    async def workflow_error(_request: Request, error: WorkflowError):
        return JSONResponse(status_code=error.status, content={"detail": str(error)})

    @app.exception_handler(IntegrityError)
    async def integrity_error(_request: Request, error: IntegrityError):
        original = error.orig
        if (
            getattr(original, "sqlstate", None) == "23505"
            or getattr(original, "sqlite_errorname", None) == "SQLITE_CONSTRAINT_UNIQUE"
        ):
            return JSONResponse(
                status_code=409, content={"detail": "A matching record already exists."}
            )
        raise error

    @app.get("/api/status")
    def status() -> StatusView:
        return StatusView(
            auth_mode=settings.auth_mode, monitor_mode=monitor.source, llm_mode=settings.llm_mode
        )

    @app.put("/api/workspace")
    def rename_workspace(data: BrandInput, principal: Principal = Depends(authenticated)):
        authorize(principal, "owner")
        if settings.auth_mode == "demo":
            raise HTTPException(403, "The demo workspace name is fixed.")
        with sessions.begin() as session:
            session.get(Workspace, principal.workspace_id).name = data.name
        return {"id": principal.workspace_id, "name": data.name}

    @app.get("/api/brands")
    def list_brands(principal: Principal = Depends(authenticated)) -> list[BrandView]:
        with sessions() as session:
            return [
                BrandView.model_validate(brand)
                for brand in Repository(session, principal.workspace_id).brands()
            ]

    @app.post("/api/brands", status_code=201)
    def create_brand(data: BrandInput, principal: Principal = Depends(authenticated)) -> BrandView:
        authorize(principal, "owner")
        with sessions.begin() as session:
            brand = ClientBrand(name=data.name, workspace_id=principal.workspace_id)
            Repository(session, principal.workspace_id).add(brand)
        return BrandView.model_validate(brand)

    @app.post("/api/brands/{brand_id}/competitors", status_code=201)
    def create_competitor(
        brand_id: str, data: CompetitorInput, principal: Principal = Depends(authenticated)
    ) -> PageView:
        authorize(principal, "owner")
        with sessions.begin() as session:
            repo = Repository(session, principal.workspace_id)
            repo.require(ClientBrand, brand_id)
            competitor = Competitor(brand_id=brand_id, name=data.name)
            repo.add(competitor)
            session.flush()
            page = MonitoredPage(competitor_id=competitor.id, url=str(data.url))
            repo.add(page)
        return page_view(competitor, page)

    @app.get("/api/brands/{brand_id}/dashboard")
    def dashboard(brand_id: str, principal: Principal = Depends(authenticated)) -> Dashboard:
        with sessions() as session:
            repo = Repository(session, principal.workspace_id)
            repo.require(ClientBrand, brand_id)
            pages = [
                page_view(competitor, page) for competitor, page in repo.pages_for_brand(brand_id)
            ]
            changes = [
                ChangeView(
                    id=change.id,
                    page_id=change.page_id,
                    timestamp=change.timestamp,
                    evidence=change.evidence,
                    analysis=analysis,
                    proposal=proposal_view(repo, proposal) if proposal else None,
                )
                for change, analysis, proposal in repo.changes_for_brand(brand_id)
            ]
            ids = [page.id for page in pages] + [change.id for change in changes]
            ids.extend(change.analysis.id for change in changes if change.analysis)
            return Dashboard(pages=pages, changes=changes, runs=repo.runs_for(ids))

    @app.get("/api/snapshots/{snapshot_id}")
    def get_snapshot(
        snapshot_id: str, principal: Principal = Depends(authenticated)
    ) -> SnapshotView:
        with sessions() as session:
            return SnapshotView.model_validate(
                Repository(session, principal.workspace_id).require(PageSnapshot, snapshot_id)
            )

    @app.post("/api/pages/{page_id}/register")
    def register(page_id: str, principal: Principal = Depends(authenticated)) -> ActionResult:
        authorize(principal, "owner", "reviewer")
        with sessions() as session:
            Repository(session, principal.workspace_id).require(MonitoredPage, page_id)
        return ActionResult(count=workflows(principal).register(page_id))

    @app.post("/api/pages/{page_id}/sync")
    def sync(page_id: str, principal: Principal = Depends(authenticated)) -> ActionResult:
        authorize(principal, "owner", "reviewer")
        with sessions() as session:
            Repository(session, principal.workspace_id).require(MonitoredPage, page_id)
        return ActionResult(count=workflows(principal).sync(page_id))

    @app.post("/api/changes/{change_id}/analyze")
    def analyze(change_id: str, principal: Principal = Depends(authenticated)) -> ActionResult:
        authorize(principal, "owner", "reviewer")
        with sessions() as session:
            Repository(session, principal.workspace_id).require(ChangeEvent, change_id)
        return ActionResult(count=workflows(principal).analyze(change_id))

    @app.post("/api/changes/{change_id}/reanalyze")
    def reanalyze(change_id: str, principal: Principal = Depends(authenticated)) -> ActionResult:
        authorize(principal, "owner", "reviewer")
        return ActionResult(count=workflows(principal).analyze(change_id, repeat=True))

    @app.get("/api/changes/{change_id}/research")
    def research_history(
        change_id: str, principal: Principal = Depends(authenticated)
    ) -> list[ResearchHistoryItem]:
        with sessions() as session:
            repo = Repository(session, principal.workspace_id)
            repo.require(ChangeEvent, change_id)
            runs = session.scalars(
                select(ResearchExecution)
                .where(
                    ResearchExecution.change_id == change_id,
                    ResearchExecution.workspace_id == principal.workspace_id,
                )
                .order_by(ResearchExecution.attempt.desc())
                .limit(50)
            ).all()
            history = []
            for run in runs:
                analysis = repo.require(Analysis, run.analysis_id) if run.analysis_id else None
                proposal = repo.proposal_for(analysis.id) if analysis else None
                history.append(
                    ResearchHistoryItem(
                        analysis=AnalysisView.model_validate(analysis) if analysis else None,
                        execution=ResearchExecutionView.model_validate(run),
                        proposal=proposal_view(repo, proposal) if proposal else None,
                    )
                )
            legacy = session.scalar(
                repo.scoped(Analysis).where(
                    Analysis.change_id == change_id,
                    ~select(ResearchExecution.id)
                    .where(ResearchExecution.analysis_id == Analysis.id)
                    .exists(),
                )
            )
            if legacy:
                proposal = repo.proposal_for(legacy.id)
                history.append(
                    ResearchHistoryItem(
                        analysis=AnalysisView.model_validate(legacy),
                        execution=None,
                        proposal=proposal_view(repo, proposal) if proposal else None,
                    )
                )
            return history

    @app.get("/api/research/usage")
    def research_usage(principal: Principal = Depends(authenticated)) -> UsageView:
        month = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        with sessions() as session:
            total, input_tokens, output_tokens, cost, priced = session.execute(
                select(
                    func.count(ResearchExecution.id),
                    func.sum(ResearchExecution.input_tokens),
                    func.sum(ResearchExecution.output_tokens),
                    func.sum(ResearchExecution.estimated_cost_usd),
                    func.count(ResearchExecution.estimated_cost_usd),
                ).where(
                    ResearchExecution.workspace_id == principal.workspace_id,
                    ResearchExecution.started_at >= int(month.timestamp()),
                )
            ).one()
        return UsageView(
            month=month.strftime("%Y-%m"),
            executions=total,
            input_tokens=input_tokens or 0,
            output_tokens=output_tokens or 0,
            estimated_cost_usd=cost,
            priced_executions=priced,
            monthly_budget_usd=settings.llm_monthly_workspace_budget_usd,
        )

    @app.post("/api/analyses/{analysis_id}/propose")
    def propose(analysis_id: str, principal: Principal = Depends(authenticated)) -> ActionResult:
        authorize(principal, "owner", "reviewer")
        with sessions() as session:
            Repository(session, principal.workspace_id).require(Analysis, analysis_id)
        return ActionResult(count=workflows(principal).propose(analysis_id))

    @app.post("/api/proposals/{proposal_id}/decision")
    def decide(
        proposal_id: str, data: DecisionInput, principal: Principal = Depends(authenticated)
    ) -> ProposalView:
        authorize(principal, "owner", "reviewer")
        with sessions.begin() as session:
            repo = Repository(session, principal.workspace_id)
            proposal = repo.decide(proposal_id, data.decision, principal.user_id, data.comment)
            return proposal_view(repo, proposal)

    @app.put("/api/pages/{page_id}/schedule")
    def change_schedule(
        page_id: str, data: ScheduleInput, principal: Principal = Depends(authenticated)
    ):
        authorize(principal, "owner", "reviewer")
        with sessions.begin() as session:
            page = Repository(session, principal.workspace_id).require(MonitoredPage, page_id)
            if data.monitoring_enabled and not page.watch_id:
                raise WorkflowError("Register the page before enabling monitoring.")
            page.monitoring_enabled = data.monitoring_enabled
            page.interval_minutes = data.interval_minutes
            page.next_check = (
                int(time()) + data.interval_minutes * 60 if data.monitoring_enabled else None
            )
        return {"ok": True}

    @app.get("/api/pages/{page_id}/executions")
    def execution_history(
        page_id: str, principal: Principal = Depends(authenticated)
    ) -> list[ExecutionView]:
        with sessions() as session:
            Repository(session, principal.workspace_id).require(MonitoredPage, page_id)
            return list(
                session.scalars(
                    select(MonitoringExecution)
                    .where(MonitoringExecution.page_id == page_id)
                    .order_by(MonitoringExecution.scheduled_at.desc(), MonitoringExecution.id)
                    .limit(50)
                )
            )

    @app.post("/api/pages/{page_id}/executions", status_code=202)
    def run_now(page_id: str, principal: Principal = Depends(authenticated)) -> ExecutionView:
        authorize(principal, "owner", "reviewer")
        with sessions.begin() as session:
            page = Repository(session, principal.workspace_id).require(MonitoredPage, page_id)
            if not page.watch_id:
                raise WorkflowError("Register the page before running monitoring.")
            execution = enqueue(session, page)
            session.flush()
            return ExecutionView.model_validate(execution)

    @app.post("/api/pages/{page_id}/executions/{execution_id}/retry", status_code=202)
    def retry_execution(
        page_id: str, execution_id: str, principal: Principal = Depends(authenticated)
    ) -> ExecutionView:
        authorize(principal, "owner", "reviewer")
        with sessions.begin() as session:
            page = Repository(session, principal.workspace_id).require(MonitoredPage, page_id)
            previous = session.scalar(
                select(MonitoringExecution).where(
                    MonitoringExecution.id == execution_id, MonitoringExecution.page_id == page.id
                )
            )
            if (
                not previous
                or previous.status != "failed"
                or (previous.error or "").startswith("configuration:")
            ):
                raise WorkflowError("That execution is not eligible for retry.")
            execution = enqueue(session, page, "retry")
            session.flush()
            return ExecutionView.model_validate(execution)

    @app.get("/api/local-inference")
    def local_inference(principal: Principal = Depends(authenticated)):
        probe = (
            analyst if getattr(analyst, "provider", None) == "ollama" else build_ollama(settings)
        )
        try:
            status = probe.health()
        finally:
            if probe is not analyst:
                probe.client.close()
        scope = (
            ResearchExecution.workspace_id == principal.workspace_id,
            ResearchExecution.provider == "ollama",
            ResearchExecution.duration_ms.is_not(None),
        )
        with sessions() as session:
            latest = session.scalar(
                select(ResearchExecution)
                .where(*scope)
                .order_by(ResearchExecution.started_at.desc(), ResearchExecution.id)
                .limit(1)
            )
            average = session.scalar(select(func.avg(ResearchExecution.duration_ms)).where(*scope))
        return {
            **status,
            "active": settings.llm_mode == "ollama",
            "last_inference": {
                "started_at": latest.started_at,
                "status": latest.status,
                "model": latest.model,
            }
            if latest
            else None,
            "mean_latency_ms": float(average) if average is not None else None,
        }

    install_evaluation_routes(app, sessions, authenticated, authorize)

    static = Path(__file__).resolve().parents[1] / "frontend" / "dist"
    if static.is_dir():
        app.mount("/", StaticFiles(directory=static, html=True), name="dashboard")
    return app


app = create_app()
