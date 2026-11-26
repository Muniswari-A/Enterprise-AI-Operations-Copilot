from typing import Optional, List
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.role import Role
from app.repositories.user_repository import user_repository
from app.repositories.role_repository import role_repository
from app.schemas.user import UserCreate, UserUpdate


class UserService:
    def __init__(self):
        self.repo = user_repository
        self.role_repo = role_repository

    def get_by_id(self, db: Session, user_id: int) -> Optional[User]:
        return self.repo.get(db, user_id)

    def get_by_email(self, db: Session, email: str) -> Optional[User]:
        return self.repo.get_by_email(db, email)

    def list_users(self, db: Session, skip: int = 0, limit: int = 100) -> List[User]:
        return self.repo.get_multi(db, skip=skip, limit=limit)

    def create_user(self, db: Session, obj_in: UserCreate, hashed_password: str) -> User:
        user_data = obj_in.model_dump(exclude={"password"})
        user_data["hashed_password"] = hashed_password
        return self.repo.create(db, obj_in=user_data)

    def update_user(self, db: Session, user: User, obj_in: UserUpdate) -> User:
        return self.repo.update(db, db_obj=user, obj_in=obj_in)

    def assign_role_to_user(self, db: Session, user_id: int, role_id: int) -> Optional[User]:
        user = self.repo.get(db, user_id)
        role = self.role_repo.get(db, role_id)
        if not user or not role:
            return None
        return self.repo.assign_role(db, user=user, role=role)

    def remove_role_from_user(self, db: Session, user_id: int, role_id: int) -> Optional[User]:
        user = self.repo.get(db, user_id)
        role = self.role_repo.get(db, role_id)
        if not user or not role:
            return None
        return self.repo.remove_role(db, user=user, role=role)


user_service = UserService()
