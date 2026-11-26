from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.role import Role
from app.repositories.base import BaseRepository
from app.schemas.user import UserCreate, UserUpdate


class UserRepository(BaseRepository[User, UserCreate, UserUpdate]):
    def __init__(self):
        super().__init__(User)

    def get_by_email(self, db: Session, email: str) -> Optional[User]:
        stmt = select(User).where(User.email == email)
        return db.scalar(stmt)

    def assign_role(self, db: Session, *, user: User, role: Role) -> User:
        if role not in user.roles:
            user.roles.append(role)
            db.add(user)
            try:
                db.commit()
                db.refresh(user)
            except Exception:
                db.rollback()
                raise
        return user

    def remove_role(self, db: Session, *, user: User, role: Role) -> User:
        if role in user.roles:
            user.roles.remove(role)
            db.add(user)
            try:
                db.commit()
                db.refresh(user)
            except Exception:
                db.rollback()
                raise
        return user


user_repository = UserRepository()
