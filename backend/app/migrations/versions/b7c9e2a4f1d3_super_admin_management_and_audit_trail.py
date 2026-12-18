"""super admin management and system-wide audit trail

Revision ID: b7c9e2a4f1d3
Revises: 4f00ae13c5c4
Create Date: 2026-12-04 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7c9e2a4f1d3"
down_revision: Union[str, Sequence[str], None] = "4f00ae13c5c4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("administrators", schema=None) as batch_op:
        batch_op.add_column(sa.Column("contact_number", sa.String(length=30), nullable=True))
        batch_op.add_column(sa.Column("created_by_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("last_modified_by_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("deleted_by_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("deletion_reason", sa.Text(), nullable=True))
        batch_op.create_foreign_key(
            batch_op.f("fk_administrators_created_by_id_administrators"),
            "administrators",
            ["created_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_administrators_last_modified_by_id_administrators"),
            "administrators",
            ["last_modified_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_administrators_deleted_by_id_administrators"),
            "administrators",
            ["deleted_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(batch_op.f("ix_administrators_created_by_id"), ["created_by_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_administrators_deleted_at"), ["deleted_at"], unique=False)

    op.create_table(
        "soft_deleted_administrators",
        sa.Column("original_admin_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("username", sa.String(length=50), nullable=False),
        sa.Column("contact_number", sa.String(length=30), nullable=True),
        sa.Column(
            "original_role",
            sa.Enum("SUPER_ADMIN", "SYSTEM_ADMIN", name="adminroletype", native_enum=False, length=32),
            nullable=False,
        ),
        sa.Column("deletion_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_by_id", sa.Uuid(), nullable=False),
        sa.Column("deletion_reason", sa.Text(), nullable=False),
        sa.Column(
            "previous_account_status",
            sa.Enum("ACTIVE", "SUSPENDED", name="adminstatus", native_enum=False, length=32),
            nullable=False,
        ),
        sa.Column("restoration_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("restored_by_id", sa.Uuid(), nullable=True),
        sa.Column(
            "restoration_status",
            sa.Enum("PENDING", "RESTORED", "FAILED", name="restorationstatus", native_enum=False, length=32),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_seed_data", sa.Boolean(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["original_admin_id"],
            ["administrators.id"],
            name=op.f("fk_soft_deleted_administrators_original_admin_id_administrators"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_soft_deleted_administrators_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["deleted_by_id"],
            ["administrators.id"],
            name=op.f("fk_soft_deleted_administrators_deleted_by_id_administrators"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["restored_by_id"],
            ["administrators.id"],
            name=op.f("fk_soft_deleted_administrators_restored_by_id_administrators"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_soft_deleted_administrators")),
        sa.UniqueConstraint(
            "original_admin_id",
            "deletion_date",
            name="uq_soft_deleted_administrators_admin_deleted",
        ),
    )
    with op.batch_alter_table("soft_deleted_administrators", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_soft_deleted_administrators_original_admin_id"), ["original_admin_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_soft_deleted_administrators_user_id"), ["user_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_soft_deleted_administrators_email"), ["email"], unique=False)
        batch_op.create_index(batch_op.f("ix_soft_deleted_administrators_deletion_date"), ["deletion_date"], unique=False)
        batch_op.create_index(batch_op.f("ix_soft_deleted_administrators_deleted_by_id"), ["deleted_by_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_soft_deleted_administrators_created_at"), ["created_at"], unique=False)
        batch_op.create_index(batch_op.f("ix_soft_deleted_administrators_is_seed_data"), ["is_seed_data"], unique=False)
        batch_op.create_index(batch_op.f("ix_soft_deleted_administrators_restoration_status"), ["restoration_status"], unique=False)
        batch_op.create_index("ix_soft_deleted_administrators_status", ["restoration_status"], unique=False)

    op.create_table(
        "audit_trails",
        sa.Column("user_id", sa.String(length=128), nullable=True),
        sa.Column("user_name", sa.String(length=200), nullable=False),
        sa.Column("actor_role", sa.String(length=32), nullable=False),
        sa.Column("date_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "status",
            sa.Enum("ATTEMPT", "SUCCESS", "FAILED", name="auditstatus", native_enum=False, length=16),
            nullable=False,
        ),
        sa.Column(
            "action_type",
            sa.Enum(
                "AUTHENTICATION",
                "ACCOUNT_MANAGEMENT",
                "ACCOUNT_RECOVERY",
                "ACCOUNT_VERIFICATION",
                "VENDOR_MANAGEMENT",
                "SERVICE_MANAGEMENT",
                "EVENT_MANAGEMENT",
                "INQUIRY_MANAGEMENT",
                "QUOTATION_MANAGEMENT",
                "BOOKING_MANAGEMENT",
                "PAYMENT_MANAGEMENT",
                "REFUND_MANAGEMENT",
                "PAYOUT_MANAGEMENT",
                "REVIEW_MANAGEMENT",
                "ADMINISTRATIVE_ACTION",
                "SYSTEM_CONFIGURATION",
                "DATA_ACCESS",
                "OTHER",
                name="auditactiontype",
                native_enum=False,
                length=48,
            ),
            nullable=False,
        ),
        sa.Column(
            "severity",
            sa.Enum("INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL", name="auditseverity", native_enum=False, length=16),
            nullable=False,
        ),
        sa.Column("target_entity", sa.String(length=80), nullable=True),
        sa.Column("target_id", sa.String(length=128), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_seed_data", sa.Boolean(), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_trails")),
    )
    with op.batch_alter_table("audit_trails", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_audit_trails_user_id"), ["user_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_audit_trails_actor_role"), ["actor_role"], unique=False)
        batch_op.create_index(batch_op.f("ix_audit_trails_date_time"), ["date_time"], unique=False)
        batch_op.create_index(batch_op.f("ix_audit_trails_status"), ["status"], unique=False)
        batch_op.create_index(batch_op.f("ix_audit_trails_action_type"), ["action_type"], unique=False)
        batch_op.create_index(batch_op.f("ix_audit_trails_severity"), ["severity"], unique=False)
        batch_op.create_index("ix_audit_trails_user_date", ["user_id", "date_time"], unique=False)
        batch_op.create_index("ix_audit_trails_status_date", ["status", "date_time"], unique=False)
        batch_op.create_index("ix_audit_trails_action_date", ["action_type", "date_time"], unique=False)
        batch_op.create_index("ix_audit_trails_severity_date", ["severity", "date_time"], unique=False)
        batch_op.create_index("ix_audit_trails_actor_date", ["actor_role", "date_time"], unique=False)
        batch_op.create_index("ix_audit_trails_target", ["target_entity", "target_id"], unique=False)
        batch_op.create_index("ix_audit_trails_correlation", ["correlation_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_audit_trails_created_at"), ["created_at"], unique=False)
        batch_op.create_index(batch_op.f("ix_audit_trails_is_seed_data"), ["is_seed_data"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("audit_trails", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_audit_trails_is_seed_data"))
        batch_op.drop_index(batch_op.f("ix_audit_trails_created_at"))
        batch_op.drop_index("ix_audit_trails_correlation")
        batch_op.drop_index("ix_audit_trails_target")
        batch_op.drop_index("ix_audit_trails_actor_date")
        batch_op.drop_index("ix_audit_trails_severity_date")
        batch_op.drop_index("ix_audit_trails_action_date")
        batch_op.drop_index("ix_audit_trails_status_date")
        batch_op.drop_index("ix_audit_trails_user_date")
        batch_op.drop_index(batch_op.f("ix_audit_trails_severity"))
        batch_op.drop_index(batch_op.f("ix_audit_trails_action_type"))
        batch_op.drop_index(batch_op.f("ix_audit_trails_status"))
        batch_op.drop_index(batch_op.f("ix_audit_trails_date_time"))
        batch_op.drop_index(batch_op.f("ix_audit_trails_actor_role"))
        batch_op.drop_index(batch_op.f("ix_audit_trails_user_id"))
    op.drop_table("audit_trails")

    with op.batch_alter_table("soft_deleted_administrators", schema=None) as batch_op:
        batch_op.drop_index("ix_soft_deleted_administrators_status")
        batch_op.drop_index(batch_op.f("ix_soft_deleted_administrators_restoration_status"))
        batch_op.drop_index(batch_op.f("ix_soft_deleted_administrators_is_seed_data"))
        batch_op.drop_index(batch_op.f("ix_soft_deleted_administrators_created_at"))
        batch_op.drop_index(batch_op.f("ix_soft_deleted_administrators_deleted_by_id"))
        batch_op.drop_index(batch_op.f("ix_soft_deleted_administrators_deletion_date"))
        batch_op.drop_index(batch_op.f("ix_soft_deleted_administrators_email"))
        batch_op.drop_index(batch_op.f("ix_soft_deleted_administrators_user_id"))
        batch_op.drop_index(batch_op.f("ix_soft_deleted_administrators_original_admin_id"))
    op.drop_table("soft_deleted_administrators")

    with op.batch_alter_table("administrators", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_administrators_deleted_at"))
        batch_op.drop_index(batch_op.f("ix_administrators_created_by_id"))
        batch_op.drop_constraint(
            batch_op.f("fk_administrators_deleted_by_id_administrators"),
            type_="foreignkey",
        )
        batch_op.drop_constraint(
            batch_op.f("fk_administrators_last_modified_by_id_administrators"),
            type_="foreignkey",
        )
        batch_op.drop_constraint(
            batch_op.f("fk_administrators_created_by_id_administrators"),
            type_="foreignkey",
        )
        batch_op.drop_column("deletion_reason")
        batch_op.drop_column("deleted_by_id")
        batch_op.drop_column("deleted_at")
        batch_op.drop_column("last_modified_by_id")
        batch_op.drop_column("created_by_id")
        batch_op.drop_column("contact_number")
