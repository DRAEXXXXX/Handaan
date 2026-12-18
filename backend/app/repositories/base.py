import uuid
from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import BaseEntity

ModelT = TypeVar("ModelT", bound=BaseEntity)


class BaseRepository(Generic[ModelT]):
    """Generic repository providing typed persistence helpers."""

    def __init__(self, session: Session, model_cls: type[ModelT]) -> None:
        self._session = session
        self._model_cls = model_cls

    def get_by_id(self, entity_id: uuid.UUID) -> ModelT | None:
        return self._session.get(self._model_cls, entity_id)

    def list_all(self, *, limit: int = 100) -> list[ModelT]:
        stmt = select(self._model_cls).limit(limit)
        return list(self._session.scalars(stmt).all())

    def add(self, entity: ModelT) -> ModelT:
        self._session.add(entity)
        self._session.flush()
        return entity
