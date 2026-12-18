"""milestone4 admin moderation and support

Revision ID: d9b2e7c4a105
Revises: c3a8d4e1f9b2
Create Date: 2026-12-09 00:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d9b2e7c4a105"
down_revision: Union[str, Sequence[str], None] = "c3a8d4e1f9b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_SERVICE_STATUS = sa.Enum(
    "DRAFT",
    "ACTIVE",
    "PAUSED",
    "ARCHIVED",
    name="servicestatus",
    native_enum=False,
    length=32,
)

NEW_SERVICE_STATUS = sa.Enum(
    "DRAFT",
    "PENDING_REVIEW",
    "ACTIVE",
    "REQUIRES_REVISION",
    "REJECTED",
    "PAUSED",
    "SUSPENDED",
    "ARCHIVED",
    name="servicestatus",
    native_enum=False,
    length=32,
)


def upgrade() -> None:
    with op.batch_alter_table("services", schema=None) as batch_op:
        batch_op.alter_column(
            "status",
            existing_type=OLD_SERVICE_STATUS,
            type_=NEW_SERVICE_STATUS,
            nullable=False,
        )
        batch_op.add_column(sa.Column("moderation_notes", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("reviewed_by_admin_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_foreign_key(
            batch_op.f("fk_services_reviewed_by_admin_id_administrators"),
            "administrators",
            ["reviewed_by_admin_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "service_moderation_reviews",
        sa.Column("service_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_admin_id", sa.Uuid(), nullable=False),
        sa.Column("previous_status", NEW_SERVICE_STATUS, nullable=False),
        sa.Column("new_status", NEW_SERVICE_STATUS, nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_seed_data", sa.Boolean(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["service_id"],
            ["services.id"],
            name=op.f("fk_service_moderation_reviews_service_id_services"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_admin_id"],
            ["administrators.id"],
            name=op.f("fk_service_moderation_reviews_reviewer_admin_id_administrators"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_service_moderation_reviews")),
    )
    with op.batch_alter_table("service_moderation_reviews", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_service_moderation_reviews_service_id"),
            ["service_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_service_moderation_reviews_reviewer_admin_id"),
            ["reviewer_admin_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_service_moderation_reviews_created_at"),
            ["created_at"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_service_moderation_reviews_is_seed_data"),
            ["is_seed_data"],
            unique=False,
        )

    with op.batch_alter_table("complaints", schema=None) as batch_op:
        batch_op.add_column(sa.Column("assigned_admin_id", sa.Uuid(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "escalated_for_refund",
                sa.Boolean(),
                server_default="0",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index(
            batch_op.f("ix_complaints_assigned_admin_id"),
            ["assigned_admin_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_complaints_assigned_admin_id_administrators"),
            "administrators",
            ["assigned_admin_id"],
            ["id"],
            ondelete="SET NULL",
        )

    with op.batch_alter_table("reviews", schema=None) as batch_op:
        batch_op.add_column(sa.Column("moderated_by_admin_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("moderation_reason", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("moderated_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index(
            batch_op.f("ix_reviews_moderated_by_admin_id"),
            ["moderated_by_admin_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_reviews_moderated_by_admin_id_administrators"),
            "administrators",
            ["moderated_by_admin_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "admin_support_requests",
        sa.Column("request_reference", sa.String(length=64), nullable=False),
        sa.Column("submitted_by_admin_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_super_admin_id", sa.Uuid(), nullable=True),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "priority",
            sa.Enum("LOW", "MEDIUM", "HIGH", "URGENT", name="ticketpriority", native_enum=False, length=24),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "OPEN",
                "IN_PROGRESS",
                "AWAITING_USER",
                "RESOLVED",
                "CLOSED",
                name="ticketstatus",
                native_enum=False,
                length=24,
            ),
            nullable=False,
        ),
        sa.Column("response_notes", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_seed_data", sa.Boolean(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["submitted_by_admin_id"],
            ["administrators.id"],
            name=op.f("fk_admin_support_requests_submitted_by_admin_id_administrators"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_super_admin_id"],
            ["administrators.id"],
            name=op.f("fk_admin_support_requests_assigned_super_admin_id_administrators"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_admin_support_requests")),
    )
    with op.batch_alter_table("admin_support_requests", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_admin_support_requests_request_reference"),
            ["request_reference"],
            unique=True,
        )
        batch_op.create_index(
            batch_op.f("ix_admin_support_requests_submitted_by_admin_id"),
            ["submitted_by_admin_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_admin_support_requests_assigned_super_admin_id"),
            ["assigned_super_admin_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_admin_support_requests_status"),
            ["status"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_admin_support_requests_created_at"),
            ["created_at"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_admin_support_requests_is_seed_data"),
            ["is_seed_data"],
            unique=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("admin_support_requests", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_admin_support_requests_is_seed_data"))
        batch_op.drop_index(batch_op.f("ix_admin_support_requests_created_at"))
        batch_op.drop_index(batch_op.f("ix_admin_support_requests_status"))
        batch_op.drop_index(batch_op.f("ix_admin_support_requests_assigned_super_admin_id"))
        batch_op.drop_index(batch_op.f("ix_admin_support_requests_submitted_by_admin_id"))
        batch_op.drop_index(batch_op.f("ix_admin_support_requests_request_reference"))
    op.drop_table("admin_support_requests")

    with op.batch_alter_table("reviews", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_reviews_moderated_by_admin_id_administrators"),
            type_="foreignkey",
        )
        batch_op.drop_index(batch_op.f("ix_reviews_moderated_by_admin_id"))
        batch_op.drop_column("moderated_at")
        batch_op.drop_column("moderation_reason")
        batch_op.drop_column("moderated_by_admin_id")

    with op.batch_alter_table("complaints", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_complaints_assigned_admin_id_administrators"),
            type_="foreignkey",
        )
        batch_op.drop_index(batch_op.f("ix_complaints_assigned_admin_id"))
        batch_op.drop_column("resolved_at")
        batch_op.drop_column("escalated_for_refund")
        batch_op.drop_column("assigned_admin_id")

    with op.batch_alter_table("service_moderation_reviews", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_service_moderation_reviews_is_seed_data"))
        batch_op.drop_index(batch_op.f("ix_service_moderation_reviews_created_at"))
        batch_op.drop_index(batch_op.f("ix_service_moderation_reviews_reviewer_admin_id"))
        batch_op.drop_index(batch_op.f("ix_service_moderation_reviews_service_id"))
    op.drop_table("service_moderation_reviews")

    with op.batch_alter_table("services", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_services_reviewed_by_admin_id_administrators"),
            type_="foreignkey",
        )
        batch_op.drop_column("reviewed_at")
        batch_op.drop_column("reviewed_by_admin_id")
        batch_op.drop_column("moderation_notes")
        batch_op.alter_column(
            "status",
            existing_type=NEW_SERVICE_STATUS,
            type_=OLD_SERVICE_STATUS,
            nullable=False,
        )
