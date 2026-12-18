"""milestone5 audit trail db triggers

Revision ID: e4f1a9b8c206
Revises: d9b2e7c4a105
Create Date: 2026-12-09 08:05:00.000000

"""

from typing import Sequence, Union

from alembic import op

from app.database.audit_triggers import (
    get_audit_trigger_drop_statements,
    get_audit_trigger_install_statements,
)


revision: str = "e4f1a9b8c206"
down_revision: Union[str, Sequence[str], None] = "d9b2e7c4a105"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    dialect_name = op.get_context().dialect.name
    for stmt in get_audit_trigger_install_statements(dialect_name):
        op.execute(stmt)


def downgrade() -> None:
    dialect_name = op.get_context().dialect.name
    for stmt in get_audit_trigger_drop_statements(dialect_name):
        op.execute(stmt)
