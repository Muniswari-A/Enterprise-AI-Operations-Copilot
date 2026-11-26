from typing import Optional, List
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.department import Department
from app.models.employee import Employee
from app.repositories.base import BaseRepository
from app.schemas.department import DepartmentCreate, DepartmentUpdate


class DepartmentRepository(BaseRepository[Department, DepartmentCreate, DepartmentUpdate]):
    def __init__(self):
        super().__init__(Department)

    def get_by_name(self, db: Session, name: str) -> Optional[Department]:
        stmt = select(Department).where(Department.name == name)
        return db.scalar(stmt)

    def get_by_code(self, db: Session, code: str) -> Optional[Department]:
        stmt = select(Department).where(Department.code == code)
        return db.scalar(stmt)

    def list_departments(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        is_active: Optional[bool] = None,
    ) -> List[Department]:
        stmt = select(Department)
        if is_active is not None:
            stmt = stmt.where(Department.is_active == is_active)
        stmt = stmt.offset(skip).limit(limit)
        return list(db.scalars(stmt).all())

    def count_active_employees(self, db: Session, department_id: int) -> int:
        stmt = (
            select(func.count(Employee.id))
            .where(Employee.department_id == department_id)
            .where(Employee.employment_status == "ACTIVE")
        )
        return db.scalar(stmt) or 0


department_repository = DepartmentRepository()
