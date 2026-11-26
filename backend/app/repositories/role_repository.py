from typing import Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.role import Role
from app.models.permission import Permission
from app.repositories.base import BaseRepository
from app.schemas.role import RoleCreate, RoleUpdate


class RoleRepository(BaseRepository[Role, RoleCreate, RoleUpdate]):
    def __init__(self):
        super().__init__(Role)

    def get_by_name(self, db: Session, name: str) -> Optional[Role]:
        stmt = select(Role).where(Role.name == name)
        return db.scalar(stmt)

    def assign_permission(self, db: Session, *, role: Role, permission: Permission) -> Role:
        if permission not in role.permissions:
            role.permissions.append(permission)
            db.add(role)
            try:
                db.commit()
                db.refresh(role)
            except Exception:
                db.rollback()
                raise
        return role

    def remove_permission(self, db: Session, *, role: Role, permission: Permission) -> Role:
        if permission in role.permissions:
            role.permissions.remove(permission)
            db.add(role)
            try:
                db.commit()
                db.refresh(role)
            except Exception:
                db.rollback()
                raise
        return role


role_repository = RoleRepository()
