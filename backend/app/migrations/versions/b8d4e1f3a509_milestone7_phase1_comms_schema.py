"""milestone7 phase1 comms schema

Revision ID: b8d4e1f3a509
Revises: a7c3d9e2f408
Create Date: 2026-12-13 19:30:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b8d4e1f3a509"
down_revision: Union[str, Sequence[str], None] = "a7c3d9e2f408"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "device_tokens",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token", sa.String(length=512), nullable=False),
        sa.Column(
            "platform",
            sa.String(length=32),
            server_default="unknown",
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_seed_data", sa.Boolean(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_device_tokens_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_device_tokens")),
        sa.UniqueConstraint("token", name=op.f("uq_device_tokens_token")),
    )
    with op.batch_alter_table("device_tokens", schema=None) as batch_op:
        batch_op.create_index(
            "ix_device_tokens_user_active",
            ["user_id", "is_active"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_device_tokens_user_id"),
            ["user_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_device_tokens_token"),
            ["token"],
            unique=True,
        )
        batch_op.create_index(
            batch_op.f("ix_device_tokens_is_active"),
            ["is_active"],
            unique=False,
        )

    op.create_table(
        "notification_preferences",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("push_enabled", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("in_app_enabled", sa.Boolean(), server_default="1", nullable=False),
        sa.Column(
            "booking_updates_enabled",
            sa.Boolean(),
            server_default="1",
            nullable=False,
        ),
        sa.Column(
            "messages_enabled",
            sa.Boolean(),
            server_default="1",
            nullable=False,
        ),
        sa.Column(
            "reviews_enabled",
            sa.Boolean(),
            server_default="1",
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_seed_data", sa.Boolean(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_notification_preferences_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notification_preferences")),
        sa.UniqueConstraint(
            "user_id",
            name=op.f("uq_notification_preferences_user_id"),
        ),
    )
    with op.batch_alter_table("notification_preferences", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_notification_preferences_user_id"),
            ["user_id"],
            unique=True,
        )

    with op.batch_alter_table("reviews", schema=None) as batch_op:
        batch_op.add_column(sa.Column("vendor_response", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("vendor_responded_at", sa.DateTime(timezone=True), nullable=True)
        )

    op.create_index(
        "uq_conversations_booking_id",
        "conversations",
        ["booking_id"],
        unique=True,
        sqlite_where=sa.text("booking_id IS NOT NULL"),
        postgresql_where=sa.text("booking_id IS NOT NULL"),
    )
    op.create_index(
        "uq_conversations_inquiry_id",
        "conversations",
        ["inquiry_id"],
        unique=True,
        sqlite_where=sa.text("inquiry_id IS NOT NULL"),
        postgresql_where=sa.text("inquiry_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_conversations_inquiry_id", table_name="conversations")
    op.drop_index("uq_conversations_booking_id", table_name="conversations")

    with op.batch_alter_table("reviews", schema=None) as batch_op:
        batch_op.drop_column("vendor_responded_at")
        batch_op.drop_column("vendor_response")

    with op.batch_alter_table("notification_preferences", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_notification_preferences_user_id"))
    op.drop_table("notification_preferences")

    with op.batch_alter_table("device_tokens", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_device_tokens_is_active"))
        batch_op.drop_index(batch_op.f("ix_device_tokens_token"))
        batch_op.drop_index(batch_op.f("ix_device_tokens_user_id"))
        batch_op.drop_index("ix_device_tokens_user_active")
    op.drop_table("device_tokens")
