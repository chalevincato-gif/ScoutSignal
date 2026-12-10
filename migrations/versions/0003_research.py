"""Versioned research execution and provider usage."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    postgres = op.get_bind().dialect.name == "postgresql"
    with op.batch_alter_table(
        "analyses", naming_convention={"uq": "uq_%(table_name)s_%(column_0_name)s"}
    ) as batch:
        batch.drop_constraint(
            "analyses_change_id_key" if postgres else "uq_analyses_change_id", type_="unique"
        )
        batch.create_index("ix_analyses_change_id", ["change_id"])
    op.create_table(
        "research_executions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("change_id", sa.String(36), sa.ForeignKey("change_events.id"), nullable=False),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("before_id", sa.String(36), sa.ForeignKey("page_snapshots.id"), nullable=False),
        sa.Column("after_id", sa.String(36), sa.ForeignKey("page_snapshots.id"), nullable=False),
        sa.Column("analysis_id", sa.String(36), sa.ForeignKey("analyses.id"), unique=True),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.String(40), nullable=False),
        sa.Column("started_at", sa.BigInteger(), nullable=False),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column("input_tokens", sa.Integer()),
        sa.Column("output_tokens", sa.Integer()),
        sa.Column("retries", sa.Integer(), nullable=False),
        sa.Column("estimated_cost_usd", sa.Double()),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("error", sa.Text()),
        sa.UniqueConstraint("change_id", "attempt"),
        sa.CheckConstraint("status IN ('running','succeeded','failed')"),
    )
    for column in ("change_id", "workspace_id"):
        op.create_index(f"ix_research_executions_{column}", "research_executions", [column])


def downgrade():
    raise RuntimeError("Restore a pre-upgrade backup to return to v0.2.")
