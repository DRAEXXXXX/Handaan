"""milestone5 firebase sync records

Revision ID: f6a2b8c9d307
Revises: e4f1a9b8c206
Create Date: 2026-12-09 08:20:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f6a2b8c9d307"
down_revision: Union[str, Sequence[str], None] = "e4f1a9b8c206"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SYNC_TYPE_ENUM = sa.Enum(
    "VERIFICATION_DECISION",
    "VENDOR_APPLICATION_DECISION",
    "USER_DISABLED_STATE",
    name="firebasesynctype",
    native_enum=False,
    length=48,
)

SYNC_STATUS_ENUM = sa.Enum(
    "PENDING",
    "IN_PROGRESS",
    "SYNCED",
    "FAILED",
    "PERMANENT_FAILURE",
    name="firebasesyncstatus",
    native_enum=False,
    length=32,
)


def upgrade() -> None:
    op.create_table(
        "firebase_sync_records",
        sa.Column("sync_type", SYNC_TYPE_ENUM, nullable=False),
        sa.Column("target_entity", sa.String(length=64), nullable=False),
        sa.Column("target_id", sa.String(length=128), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("firebase_uid", sa.String(length=128), nullable=True),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("desired_state", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            SYNC_STATUS_ENUM,
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="5", nullable=False),
        sa.Column("last_error", sa.String(length=500), nullable=True),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claimed_by", sa.String(length=64), nullable=True),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requested_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_seed_data", sa.Boolean(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_firebase_sync_records_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_admin_id"],
            ["administrators.id"],
            name=op.f("fk_firebase_sync_records_requested_by_admin_id_administrators"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_firebase_sync_records")),
        sa.UniqueConstraint(
            "idempotency_key",
            name="uq_firebase_sync_records_idempotency_key",
        ),
    )
    with op.batch_alter_table("firebase_sync_records", schema=None) as batch_op:
        batch_op.create_index(
            "ix_firebase_sync_status_next_retry",
            ["status", "next_retry_at"],
            unique=False,
        )
        batch_op.create_index(
            "ix_firebase_sync_target",
            ["sync_type", "target_entity", "target_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_firebase_sync_records_sync_type"),
            ["sync_type"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_firebase_sync_records_user_id"),
            ["user_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_firebase_sync_records_firebase_uid"),
            ["firebase_uid"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_firebase_sync_records_status"),
            ["status"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_firebase_sync_records_requested_by_admin_id"),
            ["requested_by_admin_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_firebase_sync_records_created_at"),
            ["created_at"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_firebase_sync_records_is_seed_data"),
            ["is_seed_data"],
            unique=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("firebase_sync_records", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_firebase_sync_records_is_seed_data"))
        batch_op.drop_index(batch_op.f("ix_firebase_sync_records_created_at"))
        batch_op.drop_index(batch_op.f("ix_firebase_sync_records_requested_by_admin_id"))
        batch_op.drop_index(batch_op.f("ix_firebase_sync_records_status"))
        batch_op.drop_index(batch_op.f("ix_firebase_sync_records_firebase_uid"))
        batch_op.drop_index(batch_op.f("ix_firebase_sync_records_user_id"))
        batch_op.drop_index(batch_op.f("ix_firebase_sync_records_sync_type"))
        batch_op.drop_index("ix_firebase_sync_target")
        batch_op.drop_index("ix_firebase_sync_status_next_retry")
    op.drop_table("firebase_sync_records")
