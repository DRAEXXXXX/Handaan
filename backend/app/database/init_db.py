from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.core.config import BACKEND_ROOT, get_settings
from app.database.audit_triggers import ensure_audit_trail_triggers
from app.database.base import Base
from app.database.connection import engine


def register_models() -> None:
    """Import all domain models so Base.metadata has complete table definitions."""
    import app.models  # noqa: F401


def verify_database_connection(target_engine: Engine | None = None) -> None:
    """Verify database connectivity without implicitly bypassing Alembic migrations."""
    eng = target_engine or engine
    register_models()
    with eng.connect() as conn:
        conn.execute(text("SELECT 1"))


def ensure_sqlite_dev_migrated(target_engine: Engine | None = None) -> None:
    """Apply pending Alembic migrations automatically for local SQLite dev DBs."""
    eng = target_engine or engine
    register_models()
    settings = get_settings()
    alembic_ini = BACKEND_ROOT / "alembic.ini"
    if not (settings.is_development and settings.is_sqlite and alembic_ini.exists()):
        verify_database_connection(eng)
        return

    cfg = Config(str(alembic_ini))
    # Escape '%' for Python's ConfigParser interpolation (e.g. Windows URL-encoded 'C%3A').
    safe_url = eng.url.render_as_string(hide_password=False).replace("%", "%%")
    cfg.set_main_option("sqlalchemy.url", safe_url)
    script = ScriptDirectory.from_config(cfg)
    head_rev = script.get_current_head()

    with eng.connect() as conn:
        current_rev = MigrationContext.configure(conn).get_current_revision()

    if current_rev != head_rev:
        command.upgrade(cfg, "head")


def create_all_tables_for_tests(target_engine: Engine) -> None:
    """Helper strictly for isolated in-memory test suites."""
    register_models()
    Base.metadata.create_all(bind=target_engine)
    ensure_audit_trail_triggers(target_engine)
