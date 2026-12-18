from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings


def create_db_engine(database_url: str | None = None, *, echo: bool | None = None) -> Engine:
    """Create a configured SQLAlchemy engine for PostgreSQL or SQLite dev."""
    settings = get_settings()
    url = database_url or settings.database_url
    use_echo = settings.sql_echo if echo is None else echo

    connect_args: dict[str, Any] = {}
    engine_kwargs: dict[str, Any] = {
        "echo": use_echo,
        "future": True,
        "pool_pre_ping": True,
    }

    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        if url in {"sqlite://", "sqlite:///:memory:"}:
            engine_kwargs["poolclass"] = StaticPool

    eng = create_engine(url, connect_args=connect_args, **engine_kwargs)

    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _enable_sqlite_foreign_keys(dbapi_conn: Any, _: Any) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return eng


engine: Engine = create_db_engine()
