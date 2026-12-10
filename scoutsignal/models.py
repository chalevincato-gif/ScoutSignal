from uuid import uuid4

from sqlalchemy import JSON, BigInteger, CheckConstraint, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

DEMO_WORKSPACE = "00000000-0000-0000-0000-000000000000"


def new_id() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class Identified:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)


class ClientBrand(Identified, Base):
    __tablename__ = "client_brands"
    name: Mapped[str] = mapped_column(String(120))
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_workspace_brand_name"),)


class Competitor(Identified, Base):
    __tablename__ = "competitors"
    brand_id: Mapped[str] = mapped_column(ForeignKey("client_brands.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    __table_args__ = (UniqueConstraint("brand_id", "name"),)


class MonitoredPage(Identified, Base):
    __tablename__ = "monitored_pages"
    competitor_id: Mapped[str] = mapped_column(ForeignKey("competitors.id"), index=True)
    url: Mapped[str] = mapped_column(Text)
    monitor_source: Mapped[str | None] = mapped_column(String(32))
    watch_id: Mapped[str | None] = mapped_column(String(120))
    monitoring_enabled: Mapped[bool] = mapped_column(default=False)
    interval_minutes: Mapped[int] = mapped_column(default=60)
    next_check: Mapped[int | None] = mapped_column(BigInteger, index=True)
    last_success: Mapped[int | None] = mapped_column(BigInteger)
    last_attempt: Mapped[int | None] = mapped_column(BigInteger)
    active_execution: Mapped[str | None] = mapped_column(String(36))
    lease_until: Mapped[int] = mapped_column(BigInteger, default=0)


class PageSnapshot(Identified, Base):
    __tablename__ = "page_snapshots"
    page_id: Mapped[str] = mapped_column(ForeignKey("monitored_pages.id"))
    timestamp: Mapped[int] = mapped_column(BigInteger)
    text: Mapped[str] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("page_id", "timestamp"),)


class ChangeEvent(Identified, Base):
    __tablename__ = "change_events"
    page_id: Mapped[str] = mapped_column(ForeignKey("monitored_pages.id"), index=True)
    before_id: Mapped[str] = mapped_column(ForeignKey("page_snapshots.id"))
    after_id: Mapped[str] = mapped_column(ForeignKey("page_snapshots.id"), unique=True)
    timestamp: Mapped[int] = mapped_column(BigInteger)
    evidence: Mapped[list[dict]] = mapped_column(JSON)
    before_snapshot: Mapped[PageSnapshot] = relationship(foreign_keys=[before_id])
    after_snapshot: Mapped[PageSnapshot] = relationship(foreign_keys=[after_id])


class Analysis(Identified, Base):
    __tablename__ = "analyses"
    change_id: Mapped[str] = mapped_column(ForeignKey("change_events.id"), index=True)
    result: Mapped[dict] = mapped_column(JSON)


class ExperimentProposal(Identified, Base):
    __tablename__ = "experiment_proposals"
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id"), unique=True)
    experiment: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(10), default="pending")
    decided_at: Mapped[int | None] = mapped_column(BigInteger)
    __table_args__ = (CheckConstraint("status IN ('pending','approved','rejected')"),)


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"
    entity_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    operation: Mapped[str] = mapped_column(String(12), primary_key=True)
    status: Mapped[str] = mapped_column(String(10))
    attempts: Mapped[int]
    lease_until: Mapped[int] = mapped_column(BigInteger)
    error: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (CheckConstraint("status IN ('running','succeeded','failed')"),)


class Workspace(Identified, Base):
    __tablename__ = "workspaces"
    name: Mapped[str] = mapped_column(String(120))


class User(Identified, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)


class WorkspaceMembership(Base):
    __tablename__ = "workspace_memberships"
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(8))
    __table_args__ = (CheckConstraint("role IN ('owner','reviewer','viewer')"),)


class UserSession(Base):
    __tablename__ = "user_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"))
    expires_at: Mapped[int] = mapped_column(BigInteger, index=True)


class ApprovalAudit(Identified, Base):
    __tablename__ = "approval_audits"
    proposal_id: Mapped[str] = mapped_column(ForeignKey("experiment_proposals.id"), unique=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    previous_status: Mapped[str] = mapped_column(String(10))
    new_status: Mapped[str] = mapped_column(String(10))
    timestamp: Mapped[int] = mapped_column(BigInteger)
    comment: Mapped[str | None] = mapped_column(Text)


class MonitoringExecution(Identified, Base):
    __tablename__ = "monitoring_executions"
    page_id: Mapped[str] = mapped_column(ForeignKey("monitored_pages.id"), index=True)
    retrieved: Mapped[bool] = mapped_column(default=False)
    trigger: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(12))
    scheduled_at: Mapped[int] = mapped_column(BigInteger)
    started_at: Mapped[int | None] = mapped_column(BigInteger)
    finished_at: Mapped[int | None] = mapped_column(BigInteger)
    attempts: Mapped[int] = mapped_column(default=0)
    retry_at: Mapped[int | None] = mapped_column(BigInteger)
    error: Mapped[str | None] = mapped_column(Text)


class ResearchExecution(Identified, Base):
    __tablename__ = "research_executions"
    change_id: Mapped[str] = mapped_column(ForeignKey("change_events.id"), index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    before_id: Mapped[str] = mapped_column(ForeignKey("page_snapshots.id"))
    after_id: Mapped[str] = mapped_column(ForeignKey("page_snapshots.id"))
    analysis_id: Mapped[str | None] = mapped_column(ForeignKey("analyses.id"), unique=True)
    attempt: Mapped[int]
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(Text)
    prompt_version: Mapped[str] = mapped_column(String(40))
    started_at: Mapped[int] = mapped_column(BigInteger)
    duration_ms: Mapped[int | None]
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    retries: Mapped[int] = mapped_column(default=0)
    estimated_cost_usd: Mapped[float | None]
    status: Mapped[str] = mapped_column(String(10))
    error: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (
        UniqueConstraint("change_id", "attempt"),
        CheckConstraint("status IN ('running','succeeded','failed')"),
    )


class EvaluationRun(Identified, Base):
    __tablename__ = "evaluation_runs"
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(Text)
    prompt_version: Mapped[str] = mapped_column(String(40))
    dataset_digest: Mapped[str] = mapped_column(String(64))
    config: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[int] = mapped_column(BigInteger)
    ceiling_microusd: Mapped[int | None] = mapped_column(BigInteger)
    __table_args__ = (UniqueConstraint("workspace_id", "fingerprint"),)


class EvaluationCaseResult(Identified, Base):
    __tablename__ = "evaluation_case_results"
    run_id: Mapped[str] = mapped_column(ForeignKey("evaluation_runs.id"), index=True)
    case_key: Mapped[str] = mapped_column(String(80))
    started_at: Mapped[int] = mapped_column(BigInteger)
    reserved_microusd: Mapped[int] = mapped_column(BigInteger)
    charged_microusd: Mapped[int | None] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(16))
    source: Mapped[dict] = mapped_column(JSON)
    detail: Mapped[dict | None] = mapped_column(JSON)
    raw_output: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (
        UniqueConstraint("run_id", "case_key"),
        CheckConstraint("status IN ('running','succeeded','failed')"),
    )


class EvaluationReviewBatch(Identified, Base):
    __tablename__ = "evaluation_review_batches"
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    minimum_reviewers: Mapped[int]
    created_at: Mapped[int] = mapped_column(BigInteger)
    published_at: Mapped[int | None] = mapped_column(BigInteger)


class EvaluationReviewSample(Identified, Base):
    __tablename__ = "evaluation_review_samples"
    batch_id: Mapped[str] = mapped_column(ForeignKey("evaluation_review_batches.id"), index=True)
    result_id: Mapped[str] = mapped_column(ForeignKey("evaluation_case_results.id"))
    __table_args__ = (UniqueConstraint("batch_id", "result_id"),)


class EvaluationReview(Base):
    __tablename__ = "evaluation_reviews"
    sample_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_review_samples.id"), primary_key=True
    )
    reviewer_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    scores: Mapped[dict] = mapped_column(JSON)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[int] = mapped_column(BigInteger)
