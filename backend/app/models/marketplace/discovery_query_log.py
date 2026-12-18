import uuid

from sqlalchemy import Boolean, ForeignKey, Index, Integer, JSON, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseEntity


class DiscoveryQueryLog(BaseEntity):
    """Anonymized telemetry record for AI-assisted marketplace discovery requests."""

    __tablename__ = "discovery_query_logs"
    __table_args__ = (
        Index("ix_discovery_query_logs_mode_created", "extraction_mode", "created_at"),
    )

    query_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    query_length: Mapped[int] = mapped_column(Integer, nullable=False)
    extraction_mode: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    provider_name: Mapped[str] = mapped_column(String(48), nullable=False)
    extracted_event_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
    )
    extracted_categories: Mapped[list[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )
    matched_service_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fallback_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_refinement: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), default="guest", nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
