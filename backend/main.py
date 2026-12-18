import logging
from contextlib import asynccontextmanager
from pathlib import Path

import firebase_admin
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from firebase_admin import auth, credentials, firestore
from sqlalchemy import text

from app.api.conversations import router as conversations_router
from app.api.customer_workflows import router as customer_workflows_router
from app.api.marketplace import router as marketplace_router
from app.api.notifications import router as notifications_router
from app.api.reviews_support import router as reviews_support_router
from app.api.super_admin import (
    install_super_admin_exception_handlers,
    router as super_admin_router,
)
from app.api.system_admin import router as system_admin_router
from app.api.vendor_portal import router as vendor_portal_router
from app.core.config import get_settings
from app.database.connection import engine
from app.database.init_db import ensure_sqlite_dev_migrated

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level, logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("handaan.api")


def _init_firebase_app() -> None:
    if firebase_admin._apps:
        return
    cred_path = Path(settings.firebase_credentials_path)
    if cred_path.exists():
        cred = credentials.Certificate(str(cred_path))
        firebase_admin.initialize_app(cred)
        return
    if settings.firebase_auth_emulator_host:
        firebase_admin.initialize_app(options={"projectId": "handaan-ba515"})
        return
    logger.warning(
        "Firebase service account file not found at configured path; "
        "deferring Firebase initialization until credentials are provided."
    )


_init_firebase_app()


def _get_firestore_client():
    _init_firebase_app()
    if not firebase_admin._apps:
        raise HTTPException(
            status_code=503,
            detail="Firebase Admin SDK is not initialized.",
        )
    return firestore.client()


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.is_sqlite and settings.app_env != "production":
        ensure_sqlite_dev_migrated()
    logger.info(
        "Starting %s (env=%s, slm_provider=%s)",
        settings.app_name,
        settings.app_env,
        settings.slm_provider,
    )
    yield


_is_prod = settings.app_env == "production"
_expose_docs = not _is_prod or settings.debug

app = FastAPI(
    title=settings.app_name,
    debug=settings.debug if not _is_prod else False,
    docs_url="/docs" if _expose_docs else None,
    redoc_url="/redoc" if _expose_docs else None,
    openapi_url="/openapi.json" if _expose_docs else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=(
        None if _is_prod else r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
    ),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Callback-Token"],
)

install_super_admin_exception_handlers(app)
app.include_router(super_admin_router)
app.include_router(system_admin_router)
app.include_router(marketplace_router)
app.include_router(notifications_router)
app.include_router(conversations_router)
app.include_router(reviews_support_router)
app.include_router(customer_workflows_router)
app.include_router(vendor_portal_router)


@app.get("/health")
@app.get("/api/health")
def health_check():
    """Public readiness/liveness endpoint without exposing secrets or PII."""
    db_status = "ok"
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "environment": settings.app_env,
        "database": db_status,
        "slm_provider": settings.slm_provider,
        "slm_configured": settings.has_slm_config,
    }


@app.get("/api/hello")
def read_root():
    return {"message": "Hello from FastAPI!"}


@app.get("/api/firebase-test")
def test_firestore():
    db = _get_firestore_client()
    doc_ref = db.collection("test").document("hello")
    doc_ref.set({"message": "Connected to Firebase!"})
    return doc_ref.get().to_dict()


@app.get("/api/protected")
def protected_route(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid token")

    token = authorization.split("Bearer ", 1)[1]
    try:
        _init_firebase_app()
        decoded_token = auth.verify_id_token(token)
        return {"message": "Authenticated!", "uid": decoded_token["uid"]}
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired Firebase token")
