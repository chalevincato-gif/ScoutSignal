"""Workspace ownership, authentication and monitoring execution state."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
DEMO_WORKSPACE = "00000000-0000-0000-0000-000000000000"


def upgrade():
    bind = op.get_bind()
    workspace = op.create_table(
        "workspaces",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
    )
    op.create_table(
        "workspace_memberships",
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("role", sa.String(8), nullable=False),
        sa.CheckConstraint("role IN ('owner','reviewer','viewer')"),
    )
    op.create_index("ix_workspace_memberships_user_id", "workspace_memberships", ["user_id"])
    op.create_table(
        "user_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index("ix_user_sessions_expires_at", "user_sessions", ["expires_at"])
    op.bulk_insert(workspace, [{"id": DEMO_WORKSPACE, "name": "Demo workspace"}])
    with op.batch_alter_table(
        "client_brands", naming_convention={"uq": "uq_%(table_name)s_%(column_0_name)s"}
    ) as batch:
        name = (
            "client_brands_name_key"
            if bind.dialect.name == "postgresql"
            else "uq_client_brands_name"
        )
        batch.drop_constraint(name, type_="unique")
        batch.add_column(
            sa.Column("workspace_id", sa.String(36), nullable=False, server_default=DEMO_WORKSPACE)
        )
        batch.create_foreign_key("fk_brand_workspace", "workspaces", ["workspace_id"], ["id"])
        batch.create_index("ix_client_brands_workspace_id", ["workspace_id"])
        batch.create_unique_constraint("uq_workspace_brand_name", ["workspace_id", "name"])
    for name, kind, default in (
        ("monitoring_enabled", sa.Boolean(), sa.false()),
        ("interval_minutes", sa.Integer(), "60"),
        ("next_check", sa.BigInteger(), None),
        ("last_success", sa.BigInteger(), None),
        ("last_attempt", sa.BigInteger(), None),
        ("active_execution", sa.String(36), None),
        ("lease_until", sa.BigInteger(), "0"),
    ):
        op.add_column(
            "monitored_pages",
            sa.Column(name, kind, nullable=default is None, server_default=default),
        )
    op.create_index("ix_monitored_pages_next_check", "monitored_pages", ["next_check"])
    op.create_table(
        "approval_audits",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "proposal_id",
            sa.String(36),
            sa.ForeignKey("experiment_proposals.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id")),
        sa.Column("previous_status", sa.String(10), nullable=False),
        sa.Column("new_status", sa.String(10), nullable=False),
        sa.Column("timestamp", sa.BigInteger(), nullable=False),
        sa.Column("comment", sa.Text()),
    )
    op.create_index("ix_approval_audits_workspace_id", "approval_audits", ["workspace_id"])
    op.create_table(
        "monitoring_executions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("page_id", sa.String(36), sa.ForeignKey("monitored_pages.id"), nullable=False),
        sa.Column("retrieved", sa.Boolean(), nullable=False),
        sa.Column("trigger", sa.String(12), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("scheduled_at", sa.BigInteger(), nullable=False),
        sa.Column("started_at", sa.BigInteger()),
        sa.Column("finished_at", sa.BigInteger()),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("retry_at", sa.BigInteger()),
        sa.Column("error", sa.Text()),
    )
    op.create_index("ix_monitoring_executions_page_id", "monitoring_executions", ["page_id"])
    bind.execute(
        sa.text("""
        INSERT INTO approval_audits (id, proposal_id, workspace_id, previous_status, new_status, timestamp)
        SELECT id, id, :workspace, 'pending', status, decided_at
        FROM experiment_proposals WHERE decided_at IS NOT NULL
    """),
        {"workspace": DEMO_WORKSPACE},
    )


def downgrade():
    raise RuntimeError("Restore a pre-upgrade backup to return to v0.1 without losing v0.2 data.")
