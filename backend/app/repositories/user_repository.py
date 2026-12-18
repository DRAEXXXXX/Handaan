from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.identity import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """Repository for User identity lookups across email, username, and Firebase UID."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, User)

    def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email.strip().lower())
        return self._session.scalar(stmt)

    def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(User.username == username.strip().lower())
        return self._session.scalar(stmt)

    def get_by_firebase_uid(self, firebase_uid: str) -> User | None:
        stmt = select(User).where(User.firebase_uid == firebase_uid)
        return self._session.scalar(stmt)
