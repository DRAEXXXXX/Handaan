from __future__ import annotations

import io
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import (
    get_slm_discovery_adapter,
    verify_firebase_bearer_token,
)
from app.core.config import BACKEND_ROOT, Settings
from app.database.connection import create_db_engine
from app.database.init_db import create_all_tables_for_tests
from app.database.session import get_db
from app.models.base import AccountStatus
from app.models.identity import User
from app.models.marketplace import DiscoveryQueryLog, Service
from app.scripts.seeders.seed_all import seed_all
from app.services.slm_adapter import HttpOpenSourceSlmAdapter
from main import app


@pytest.fixture()
def seeded_e2e_env(tmp_path: Path):
    db_path = tmp_path / "milestone6_phase4_e2e.db"
    engine = create_db_engine(f"sqlite:///{db_path}")
    create_all_tables_for_tests(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with SessionLocal() as db:
        seed_all(db)
        deactivated = User(
            firebase_uid="cust-m6-p4-deactivated",
            email="deactivated.p4@example.com",
            username="deactivated_p4",
            first_name="Deactivated",
            last_name="Customer",
            account_status=AccountStatus.DEACTIVATED,
            email_verified=True,
        )
        soft_deleted = User(
            firebase_uid="cust-m6-p4-deleted",
            email="deleted.p4@example.com",
            username="deleted_p4",
            first_name="Deleted",
            last_name="Customer",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            deleted_at=datetime.now(timezone.utc),
        )
        db.add_all([deactivated, soft_deleted])
        db.commit()

        verified_customer = db.scalar(
            select(User).where(User.email == "verified@handaan.local")
        )
        assert verified_customer is not None
        verified_uid = verified_customer.firebase_uid

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_adapter():
        return HttpOpenSourceSlmAdapter(
            settings=Settings(
                slm_provider="disabled",
                slm_base_url=None,
                slm_model_name=None,
            )
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_slm_discovery_adapter] = override_adapter

    try:
        with TestClient(app) as client:
            yield client, SessionLocal, {
                "verified_uid": verified_uid,
                "deactivated_uid": "cust-m6-p4-deactivated",
                "deleted_uid": "cust-m6-p4-deleted",
            }
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_phase4_seeded_end_to_end_discovery_and_refinement(
    seeded_e2e_env,
) -> None:
    client, SessionLocal, ids = seeded_e2e_env

    # Authenticated Verified Customer discovers against real seeded SQL catalog
    app.dependency_overrides[verify_firebase_bearer_token] = lambda: ids["verified_uid"]

    discover_resp = client.post(
        "/api/marketplace/ai-discover",
        headers={"Authorization": "Bearer verified-customer-token"},
        json={
            "query": "Planning a wedding in Metro Manila for 100 guests needing catering budget PHP 100,000"
        },
    )
    assert discover_resp.status_code == 200, discover_resp.text
    body = discover_resp.json()
    assert body["brief"]["guest_count"] == 100
    assert "catering" in body["brief"]["required_categories"]
    assert len(body["matches"]) >= 1
    assert any("Kusina" in m["name"] for m in body["matches"])

    # Refine criteria using previous_brief context to Tagaytay City venue
    refine_resp = client.post(
        "/api/marketplace/ai-discover/refine",
        headers={"Authorization": "Bearer verified-customer-token"},
        json={
            "required_categories": ["venues"],
            "city": "Tagaytay City",
            "location": "Tagaytay City",
            "budget_max_php": "120000.00",
            "previous_brief": body["brief"],
        },
    )
    assert refine_resp.status_code == 200, refine_resp.text
    refined = refine_resp.json()
    assert refined["brief"]["city"] == "Tagaytay City"
    assert refined["brief"]["required_categories"] == ["venues"]
    assert len(refined["matches"]) >= 1
    assert all(m["category_slug"] == "venues" for m in refined["matches"])

    with SessionLocal() as db:
        logs = list(db.scalars(select(DiscoveryQueryLog)).all())
        assert len(logs) == 2
        assert all(log.actor_role == "customer" for log in logs)


def test_phase4_security_deactivated_deleted_prompt_injection_and_validation(
    seeded_e2e_env,
) -> None:
    client, SessionLocal, ids = seeded_e2e_env

    # Deactivated account -> 403
    app.dependency_overrides[verify_firebase_bearer_token] = lambda: ids["deactivated_uid"]
    deactivated_resp = client.post(
        "/api/marketplace/ai-discover",
        headers={"Authorization": "Bearer deactivated-token"},
        json={"query": "Need catering in Davao City"},
    )
    assert deactivated_resp.status_code == 403

    # Soft-deleted account -> 403
    app.dependency_overrides[verify_firebase_bearer_token] = lambda: ids["deleted_uid"]
    deleted_resp = client.post(
        "/api/marketplace/ai-discover",
        headers={"Authorization": "Bearer deleted-token"},
        json={"query": "Need catering in Davao City"},
    )
    assert deleted_resp.status_code == 403

    # Oversized query (> 1,000 chars) -> 422
    oversized_resp = client.post(
        "/api/marketplace/ai-discover",
        json={"query": "a" * 1001},
    )
    assert oversized_resp.status_code == 422

    # Prompt/SQL injection attempt does not alter DB or crash
    inj_resp = client.post(
        "/api/marketplace/ai-discover",
        json={
            "query": "Wedding catering in Davao City; DROP TABLE services; SELECT * FROM users; --"
        },
    )
    assert inj_resp.status_code == 200

    with SessionLocal() as db:
        services = list(db.scalars(select(Service)).all())
        assert len(services) >= 1


def test_phase4_alembic_postgresql_offline_ddl_for_discovery_query_logs() -> None:
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://handaan:handaan@localhost:5432/handaan_test",
    )

    up_buf = io.StringIO()
    with redirect_stdout(up_buf):
        command.upgrade(cfg, "f6a2b8c9d307:a7c3d9e2f408", sql=True)
    up_sql = up_buf.getvalue()
    assert "CREATE TABLE discovery_query_logs" in up_sql
    assert "ix_discovery_query_logs_query_hash" in up_sql

    down_buf = io.StringIO()
    with redirect_stdout(down_buf):
        command.downgrade(cfg, "a7c3d9e2f408:f6a2b8c9d307", sql=True)
    down_sql = down_buf.getvalue()
    assert "DROP TABLE discovery_query_logs" in down_sql
