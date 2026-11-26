from typing import Optional, List
from sqlalchemy.orm import Session

from app.models.role import Role
from app.models.permission import Permission
from app.repositories.role_repository import role_repository
from app.schemas.role import RoleCreate, RoleUpdate


class RoleService:
    def __init__(self):
        self.repo = role_repository

    def get_by_id(self, db: Session, role_id: int) -> Optional[Role]:
        return self.repo.get(db, role_id)

    def get_by_name(self, db: Session, name: str) -> Optional[Role]:
        return self.repo.get_by_name(db, name)

    def list_roles(self, db: Session, skip: int = 0, limit: int = 100) -> List[Role]:
        return self.repo.get_multi(db, skip=skip, limit=limit)

    def create_role(self, db: Session, obj_in: RoleCreate) -> Role:
        return self.repo.create(db, obj_in=obj_in)

    def update_role(self, db: Session, role: Role, obj_in: RoleUpdate) -> Role:
        return self.repo.update(db, db_obj=role, obj_in=obj_in)

    def assign_permission_to_role(self, db: Session, role: Role, permission: Permission) -> Role:
        return self.repo.assign_permission(db, role=role, permission=permission)

    def remove_permission_from_role(self, db: Session, role: Role, permission: Permission) -> Role:
        return self.repo.remove_permission(db, role=role, permission=permission)


role_service = RoleService()
