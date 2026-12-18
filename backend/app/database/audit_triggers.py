"""Dialect-aware database trigger helpers enforcing ``audit_trails`` immutability."""

from __future__ import annotations

from sqlalchemy import Connection, Engine

AUDIT_TRAILS_TABLE = "audit_trails"
SQLITE_UPDATE_TRIGGER = "trg_audit_trails_prevent_update"
SQLITE_DELETE_TRIGGER = "trg_audit_trails_prevent_delete"
PG_TRIGGER_FUNCTION = "prevent_audit_trail_mutation"
PG_UPDATE_TRIGGER = "trg_audit_trails_prevent_update"
PG_DELETE_TRIGGER = "trg_audit_trails_prevent_delete"


def get_sqlite_audit_trigger_install_statements() -> tuple[str, ...]:
    """Return idempotent SQLite DDL statements blocking UPDATE/DELETE on ``audit_trails``."""
    return (
        f"""
        CREATE TRIGGER IF NOT EXISTS {SQLITE_UPDATE_TRIGGER}
        BEFORE UPDATE ON {AUDIT_TRAILS_TABLE}
        FOR EACH ROW
        BEGIN
            SELECT RAISE(ABORT, 'Audit trail records are append-only and cannot be updated.');
        END
        """.strip(),
        f"""
        CREATE TRIGGER IF NOT EXISTS {SQLITE_DELETE_TRIGGER}
        BEFORE DELETE ON {AUDIT_TRAILS_TABLE}
        FOR EACH ROW
        BEGIN
            SELECT RAISE(ABORT, 'Audit trail records are append-only and cannot be deleted.');
        END
        """.strip(),
    )


def get_sqlite_audit_trigger_drop_statements() -> tuple[str, ...]:
    """Return SQLite DDL statements removing ``audit_trails`` immutability triggers."""
    return (
        f"DROP TRIGGER IF EXISTS {SQLITE_UPDATE_TRIGGER}",
        f"DROP TRIGGER IF EXISTS {SQLITE_DELETE_TRIGGER}",
    )


def get_postgresql_audit_trigger_install_statements() -> tuple[str, ...]:
    """Return idempotent PostgreSQL DDL statements blocking UPDATE/DELETE on ``audit_trails``."""
    return (
        f"""
        CREATE OR REPLACE FUNCTION {PG_TRIGGER_FUNCTION}()
        RETURNS TRIGGER
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION 'Audit trail records are append-only and cannot be modified or deleted (blocked %).', TG_OP
                USING ERRCODE = 'restrict_violation';
        END;
        $$
        """.strip(),
        f"DROP TRIGGER IF EXISTS {PG_UPDATE_TRIGGER} ON {AUDIT_TRAILS_TABLE}",
        f"""
        CREATE TRIGGER {PG_UPDATE_TRIGGER}
        BEFORE UPDATE ON {AUDIT_TRAILS_TABLE}
        FOR EACH ROW
        EXECUTE FUNCTION {PG_TRIGGER_FUNCTION}()
        """.strip(),
        f"DROP TRIGGER IF EXISTS {PG_DELETE_TRIGGER} ON {AUDIT_TRAILS_TABLE}",
        f"""
        CREATE TRIGGER {PG_DELETE_TRIGGER}
        BEFORE DELETE ON {AUDIT_TRAILS_TABLE}
        FOR EACH ROW
        EXECUTE FUNCTION {PG_TRIGGER_FUNCTION}()
        """.strip(),
    )


def get_postgresql_audit_trigger_drop_statements() -> tuple[str, ...]:
    """Return PostgreSQL DDL statements removing triggers and trigger function safely."""
    return (
        f"DROP TRIGGER IF EXISTS {PG_UPDATE_TRIGGER} ON {AUDIT_TRAILS_TABLE}",
        f"DROP TRIGGER IF EXISTS {PG_DELETE_TRIGGER} ON {AUDIT_TRAILS_TABLE}",
        f"DROP FUNCTION IF EXISTS {PG_TRIGGER_FUNCTION}()",
    )


def get_audit_trigger_install_statements(dialect_name: str) -> tuple[str, ...]:
    """Dispatch dialect-appropriate audit trigger installation SQL statements."""
    normalized = dialect_name.lower()
    if normalized == "sqlite":
        return get_sqlite_audit_trigger_install_statements()
    if normalized == "postgresql":
        return get_postgresql_audit_trigger_install_statements()
    raise ValueError(f"Unsupported database dialect for audit triggers: {dialect_name}")


def get_audit_trigger_drop_statements(dialect_name: str) -> tuple[str, ...]:
    """Dispatch dialect-appropriate audit trigger removal SQL statements."""
    normalized = dialect_name.lower()
    if normalized == "sqlite":
        return get_sqlite_audit_trigger_drop_statements()
    if normalized == "postgresql":
        return get_postgresql_audit_trigger_drop_statements()
    raise ValueError(f"Unsupported database dialect for audit triggers: {dialect_name}")


def install_audit_trail_triggers(
    connection: Connection,
    dialect_name: str | None = None,
) -> None:
    """Install ``audit_trails`` immutability triggers on an active connection."""
    dialect = (dialect_name or connection.dialect.name).lower()
    for stmt in get_audit_trigger_install_statements(dialect):
        connection.exec_driver_sql(stmt)


def drop_audit_trail_triggers(
    connection: Connection,
    dialect_name: str | None = None,
) -> None:
    """Remove ``audit_trails`` immutability triggers from an active connection."""
    dialect = (dialect_name or connection.dialect.name).lower()
    for stmt in get_audit_trigger_drop_statements(dialect):
        connection.exec_driver_sql(stmt)


def ensure_audit_trail_triggers(target_engine: Engine) -> None:
    """Idempotently install ``audit_trails`` immutability triggers on an engine."""
    with target_engine.begin() as conn:
        install_audit_trail_triggers(conn)
