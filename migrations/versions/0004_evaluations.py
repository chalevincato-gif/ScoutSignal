"""Workspace benchmark history, blind mappings and individual reviews."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade():
    op.create_table(
        "evaluation_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.String(40), nullable=False),
        sa.Column("dataset_digest", sa.String(64), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sa.Column("ceiling_microusd", sa.BigInteger()),
        sa.UniqueConstraint("workspace_id", "fingerprint"),
    )
    op.create_table(
        "evaluation_case_results",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("evaluation_runs.id"), nullable=False),
        sa.Column("case_key", sa.String(80), nullable=False),
        sa.Column("started_at", sa.BigInteger(), nullable=False),
        sa.Column("reserved_microusd", sa.BigInteger(), nullable=False),
        sa.Column("charged_microusd", sa.BigInteger()),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("source", sa.JSON(), nullable=False),
        sa.Column("detail", sa.JSON()),
        sa.Column("raw_output", sa.Text()),
        sa.UniqueConstraint("run_id", "case_key"),
        sa.CheckConstraint("status IN ('running','succeeded','failed')"),
    )
    op.create_table(
        "evaluation_review_batches",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("minimum_reviewers", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sa.Column("published_at", sa.BigInteger()),
    )
    op.create_table(
        "evaluation_review_samples",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "batch_id", sa.String(36), sa.ForeignKey("evaluation_review_batches.id"), nullable=False
        ),
        sa.Column(
            "result_id", sa.String(36), sa.ForeignKey("evaluation_case_results.id"), nullable=False
        ),
        sa.UniqueConstraint("batch_id", "result_id"),
    )
    op.create_table(
        "evaluation_reviews",
        sa.Column(
            "sample_id",
            sa.String(36),
            sa.ForeignKey("evaluation_review_samples.id"),
            primary_key=True,
        ),
        sa.Column("reviewer_id", sa.String(36), primary_key=True),
        sa.Column("scores", sa.JSON(), nullable=False),
        sa.Column("comment", sa.Text()),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
    )
    for table, column in (
        ("evaluation_runs", "workspace_id"),
        ("evaluation_case_results", "run_id"),
        ("evaluation_review_batches", "workspace_id"),
        ("evaluation_review_samples", "batch_id"),
    ):
        op.create_index(f"ix_{table}_{column}", table, [column])


def downgrade():
    raise RuntimeError("Restore a backup to return to v0.3 without losing evaluation history.")
