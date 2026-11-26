from typing import Optional, List, Tuple, Set
from sqlalchemy import select, or_, func
from sqlalchemy.orm import Session, selectinload

from app.models.employee import Employee
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.employee import EmployeeCreate, EmployeeUpdate


class EmployeeRepository(BaseRepository[Employee, EmployeeCreate, EmployeeUpdate]):
    def __init__(self):
        super().__init__(Employee)

    def get_with_relations(self, db: Session, employee_id: int) -> Optional[Employee]:
        stmt = (
            select(Employee)
            .where(Employee.id == employee_id)
            .options(
                selectinload(Employee.department),
                selectinload(Employee.user),
                selectinload(Employee.reporting_manager),
            )
        )
        return db.scalar(stmt)

    def get_by_code(self, db: Session, employee_code: str) -> Optional[Employee]:
        stmt = select(Employee).where(Employee.employee_code == employee_code)
        return db.scalar(stmt)

    def get_by_user_id(self, db: Session, user_id: int) -> Optional[Employee]:
        stmt = (
            select(Employee)
            .where(Employee.user_id == user_id)
            .options(
                selectinload(Employee.department),
                selectinload(Employee.user),
            )
        )
        return db.scalar(stmt)

    def get_by_department(
        self,
        db: Session,
        department_id: int,
        allowed_employee_ids: Optional[Set[int]] = None,
    ) -> List[Employee]:
        stmt = (
            select(Employee)
            .where(Employee.department_id == department_id)
            .options(selectinload(Employee.department))
        )
        if allowed_employee_ids is not None:
            stmt = stmt.where(Employee.id.in_(allowed_employee_ids))
        return list(db.scalars(stmt).all())

    def get_subordinates(self, db: Session, manager_id: int) -> List[Employee]:
        stmt = (
            select(Employee)
            .where(Employee.reporting_manager_id == manager_id)
            .options(selectinload(Employee.department))
        )
        return list(db.scalars(stmt).all())

    def get_all_subordinate_ids(self, db: Session, manager_id: int) -> Set[int]:
        """
        Iteratively retrieve all direct and indirect subordinate employee IDs.
        Guaranteed to exclude the manager_id itself.
        """
        subordinate_ids: Set[int] = set()
        visited: Set[int] = {manager_id}
        to_process = [manager_id]

        while to_process:
            current_id = to_process.pop()
            stmt = select(Employee.id).where(
                Employee.reporting_manager_id == current_id,
                Employee.id != current_id,
            )
            sub_ids = list(db.scalars(stmt).all())
            for sub_id in sub_ids:
                if sub_id not in visited:
                    visited.add(sub_id)
                    subordinate_ids.add(sub_id)
                    to_process.append(sub_id)

        return subordinate_ids

    def filter_and_paginate(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        department_id: Optional[int] = None,
        employment_status: Optional[str] = None,
        designation: Optional[str] = None,
        allowed_employee_ids: Optional[Set[int]] = None,
    ) -> Tuple[List[Employee], int]:
        stmt = select(Employee).options(
            selectinload(Employee.department),
            selectinload(Employee.user),
        )
        count_stmt = select(func.count(Employee.id))

        if isinstance(allowed_employee_ids, (set, list, tuple)):
            stmt = stmt.where(Employee.id.in_(allowed_employee_ids))
            count_stmt = count_stmt.where(Employee.id.in_(allowed_employee_ids))

        if isinstance(department_id, int):
            stmt = stmt.where(Employee.department_id == department_id)
            count_stmt = count_stmt.where(Employee.department_id == department_id)

        if isinstance(employment_status, str) and employment_status.strip():
            stmt = stmt.where(Employee.employment_status == employment_status.strip().upper())
            count_stmt = count_stmt.where(Employee.employment_status == employment_status.strip().upper())

        if isinstance(designation, str) and designation.strip():
            stmt = stmt.where(Employee.designation.ilike(f"%{designation.strip()}%"))
            count_stmt = count_stmt.where(Employee.designation.ilike(f"%{designation.strip()}%"))

        if isinstance(search, str) and search.strip():
            term = f"%{search.strip()}%"
            search_clause = or_(
                Employee.full_name.ilike(term),
                Employee.employee_code.ilike(term),
                Employee.work_email.ilike(term),
            )
            stmt = stmt.where(search_clause)
            count_stmt = count_stmt.where(search_clause)

        total = db.scalar(count_stmt) or 0
        items = list(db.scalars(stmt.offset(skip).limit(limit)).all())
        return items, total


employee_repository = EmployeeRepository()
