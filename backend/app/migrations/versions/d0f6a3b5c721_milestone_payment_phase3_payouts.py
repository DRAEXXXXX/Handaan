"""milestone payment phase3 payouts

Revision ID: d0f6a3b5c721
Revises: c9e5f2a4b610
Create Date: 2026-12-14 03:30:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d0f6a3b5c721"
down_revision: Union[str, Sequence[str], None] = "c9e5f2a4b610"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("payouts", schema=None) as batch_op:
        batch_op.add_column(sa.Column("admin_notes", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("disbursed_by_admin_id", sa.Uuid(), nullable=True)
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_payouts_disbursed_by_admin_id_administrators"),
            "administrators",
            ["disbursed_by_admin_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            batch_op.f("ix_payouts_disbursed_by_admin_id"),
            ["disbursed_by_admin_id"],
            unique=False,
        )
        batch_op.create_index(
            "uq_payouts_transaction_id",
            ["transaction_id"],
            unique=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("payouts", schema=None) as batch_op:
        batch_op.drop_index("uq_payouts_transaction_id")
        batch_op.drop_index(batch_op.f("ix_payouts_disbursed_by_admin_id"))
        batch_op.drop_constraint(
            batch_op.f("fk_payouts_disbursed_by_admin_id_administrators"),
            type_="foreignkey",
        )
        batch_op.drop_column("disbursed_by_admin_id")
        batch_op.drop_column("admin_notes")
