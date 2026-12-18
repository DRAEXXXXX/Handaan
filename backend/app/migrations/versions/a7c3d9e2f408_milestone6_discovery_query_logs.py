"""milestone6 discovery query logs

Revision ID: a7c3d9e2f408
Revises: f6a2b8c9d307
Create Date: 2026-12-13 00:45:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7c3d9e2f408"
down_revision: Union[str, Sequence[str], None] = "f6a2b8c9d307"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "discovery_query_logs",
        sa.Column("query_hash", sa.String(length=64), nullable=False),
        sa.Column("query_length", sa.Integer(), nullable=False),
        sa.Column("extraction_mode", sa.String(length=32), nullable=False),
        sa.Column("provider_name", sa.String(length=48), nullable=False),
        sa.Column("extracted_event_type", sa.String(length=64), nullable=True),
        sa.Column("extracted_categories", sa.JSON(), nullable=False),
        sa.Column(
            "matched_service_count",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column("latency_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("fallback_used", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("is_refinement", sa.Boolean(), server_default="0", nullable=False),
        sa.Column(
            "actor_role",
            sa.String(length=32),
            server_default="guest",
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_seed_data", sa.Boolean(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_discovery_query_logs_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_discovery_query_logs")),
    )
    with op.batch_alter_table("discovery_query_logs", schema=None) as batch_op:
        batch_op.create_index(
            "ix_discovery_query_logs_mode_created",
            ["extraction_mode", "created_at"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_discovery_query_logs_query_hash"),
            ["query_hash"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_discovery_query_logs_extraction_mode"),
            ["extraction_mode"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_discovery_query_logs_extracted_event_type"),
            ["extracted_event_type"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_discovery_query_logs_user_id"),
            ["user_id"],
            unique=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("discovery_query_logs", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_discovery_query_logs_user_id"))
        batch_op.drop_index(batch_op.f("ix_discovery_query_logs_extracted_event_type"))
        batch_op.drop_index(batch_op.f("ix_discovery_query_logs_extraction_mode"))
        batch_op.drop_index(batch_op.f("ix_discovery_query_logs_query_hash"))
        batch_op.drop_index("ix_discovery_query_logs_mode_created")

    op.drop_table("discovery_query_logs")
