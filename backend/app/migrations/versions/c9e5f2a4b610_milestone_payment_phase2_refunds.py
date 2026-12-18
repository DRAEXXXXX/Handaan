"""milestone payment phase2 refunds

Revision ID: c9e5f2a4b610
Revises: b8d4e1f3a509
Create Date: 2026-12-14 03:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c9e5f2a4b610"
down_revision: Union[str, Sequence[str], None] = "b8d4e1f3a509"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("refunds", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("gateway_refund_reference", sa.String(length=120), nullable=True)
        )
        batch_op.add_column(sa.Column("decision_reason", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("failure_reason", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("reviewed_by_admin_id", sa.Uuid(), nullable=True)
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_refunds_reviewed_by_admin_id_administrators"),
            "administrators",
            ["reviewed_by_admin_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            batch_op.f("ix_refunds_gateway_refund_reference"),
            ["gateway_refund_reference"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_refunds_reviewed_by_admin_id"),
            ["reviewed_by_admin_id"],
            unique=False,
        )

    op.create_index(
        "uq_refunds_active_payment",
        "refunds",
        ["payment_id"],
        unique=True,
        sqlite_where=sa.text("status IN ('REQUESTED', 'PROCESSING', 'COMPLETED')"),
        postgresql_where=sa.text("status IN ('REQUESTED', 'PROCESSING', 'COMPLETED')"),
    )


def downgrade() -> None:
    op.drop_index("uq_refunds_active_payment", table_name="refunds")

    with op.batch_alter_table("refunds", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_refunds_reviewed_by_admin_id"))
        batch_op.drop_index(batch_op.f("ix_refunds_gateway_refund_reference"))
        batch_op.drop_constraint(
            batch_op.f("fk_refunds_reviewed_by_admin_id_administrators"),
            type_="foreignkey",
        )
        batch_op.drop_column("reviewed_by_admin_id")
        batch_op.drop_column("failure_reason")
        batch_op.drop_column("decision_reason")
        batch_op.drop_column("gateway_refund_reference")
