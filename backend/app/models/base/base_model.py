from app.database.base import Base

from .mixins import SeedTagMixin, TimestampMixin, UUIDMixin


class BaseEntity(Base, UUIDMixin, TimestampMixin, SeedTagMixin):
    """Abstract base entity providing UUID PK, UTC timestamps, and seed tagging."""

    __abstract__ = True

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(id={self.id})>"
