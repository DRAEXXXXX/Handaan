"""booking workflows direct and quotation

Revision ID: c3a8d4e1f9b2
Revises: b7c9e2a4f1d3
Create Date: 2026-12-09 00:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c3a8d4e1f9b2"
down_revision: Union[str, Sequence[str], None] = "b7c9e2a4f1d3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BOOKING_TYPE_ENUM = sa.Enum(
    "DIRECT",
    "QUOTATION",
    name="bookingtype",
    native_enum=False,
    length=24,
)


def upgrade() -> None:
    with op.batch_alter_table("bookings", schema=None) as batch_op:
        batch_op.add_column(sa.Column("booking_type", BOOKING_TYPE_ENUM, nullable=True))
        batch_op.add_column(sa.Column("service_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("service_package_id", sa.Uuid(), nullable=True))

    op.execute(
        sa.text(
            "UPDATE bookings "
            "SET booking_type = CASE "
            "WHEN accepted_quotation_id IS NOT NULL THEN 'QUOTATION' "
            "ELSE 'DIRECT' END "
            "WHERE booking_type IS NULL"
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE bookings
            SET service_id = COALESCE(
                (
                    SELECT qi.service_id
                    FROM quotation_items qi
                    WHERE qi.quotation_id = bookings.accepted_quotation_id
                      AND qi.service_id IS NOT NULL
                    ORDER BY qi.created_at ASC
                    LIMIT 1
                ),
                (
                    SELECT ins.service_id
                    FROM quotations q
                    JOIN inquiry_services ins ON ins.inquiry_id = q.inquiry_id
                    WHERE q.id = bookings.accepted_quotation_id
                      AND ins.service_id IS NOT NULL
                    ORDER BY ins.created_at ASC
                    LIMIT 1
                ),
                (
                    SELECT s.id
                    FROM services s
                    WHERE s.vendor_id = bookings.vendor_id
                    ORDER BY s.created_at ASC
                    LIMIT 1
                )
            )
            WHERE service_id IS NULL
            """
        )
    )

    with op.batch_alter_table("bookings", schema=None) as batch_op:
        batch_op.alter_column(
            "booking_type",
            existing_type=BOOKING_TYPE_ENUM,
            nullable=False,
        )
        batch_op.alter_column(
            "service_id",
            existing_type=sa.Uuid(),
            nullable=False,
        )
        batch_op.alter_column(
            "accepted_quotation_id",
            existing_type=sa.Uuid(),
            nullable=True,
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_bookings_service_id_services"),
            "services",
            ["service_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_bookings_service_package_id_service_packages"),
            "service_packages",
            ["service_package_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            batch_op.f("ix_bookings_booking_type"),
            ["booking_type"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_bookings_service_id"),
            ["service_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_bookings_service_package_id"),
            ["service_package_id"],
            unique=False,
        )
        batch_op.create_check_constraint(
            batch_op.f("ck_bookings_type_quotation_consistency"),
            "(booking_type = 'QUOTATION' AND accepted_quotation_id IS NOT NULL) "
            "OR (booking_type = 'DIRECT' AND accepted_quotation_id IS NULL)",
        )


def downgrade() -> None:
    with op.batch_alter_table("bookings", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("ck_bookings_type_quotation_consistency"),
            type_="check",
        )
        batch_op.drop_index(batch_op.f("ix_bookings_service_package_id"))
        batch_op.drop_index(batch_op.f("ix_bookings_service_id"))
        batch_op.drop_index(batch_op.f("ix_bookings_booking_type"))
        batch_op.drop_constraint(
            batch_op.f("fk_bookings_service_package_id_service_packages"),
            type_="foreignkey",
        )
        batch_op.drop_constraint(
            batch_op.f("fk_bookings_service_id_services"),
            type_="foreignkey",
        )
        batch_op.alter_column(
            "accepted_quotation_id",
            existing_type=sa.Uuid(),
            nullable=False,
        )
        batch_op.drop_column("service_package_id")
        batch_op.drop_column("service_id")
        batch_op.drop_column("booking_type")
