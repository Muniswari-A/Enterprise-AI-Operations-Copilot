from typing import Optional, List
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.department import Department
from app.models.employee import Employee
from app.models.user import User
from app.repositories.department_repository import department_repository
from app.repositories.employee_repository import employee_repository
from app.schemas.department import DepartmentCreate, DepartmentUpdate
from app.schemas.employee import EmployeeRead
from app.services.employee_service import employee_service
from app.core.roles_data import (
    ROLE_SUPER_ADMIN,
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_EMPLOYEE,
    ROLE_FINANCE,
    ROLE_IT_SUPPORT,
)


class DepartmentService:
    def __init__(self):
        self.repo = department_repository
        self.emp_repo = employee_repository

    def create_department(self, db: Session, obj_in: DepartmentCreate, current_user: User) -> Department:
        user_roles = {r.name for r in current_user.roles}
        if ROLE_SUPER_ADMIN not in user_roles and ROLE_HR_ADMIN not in user_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Only HR administrators can create departments.",
            )

        # Check duplicate department name
        if self.repo.get_by_name(db, obj_in.name):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Department with name '{obj_in.name}' already exists.",
            )

        # Check duplicate department code
        if obj_in.code and self.repo.get_by_code(db, obj_in.code.strip().upper()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Department with code '{obj_in.code}' already exists.",
            )

        # Validate department head if specified
        if obj_in.head_id is not None:
            head_emp = self.emp_repo.get(db, obj_in.head_id)
            if not head_emp:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Designated department head employee (ID {obj_in.head_id}) does not exist.",
                )
            if head_emp.employment_status != "ACTIVE":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Department head must be an ACTIVE employee.",
                )

        dept_data = obj_in.model_dump()
        if dept_data.get("code"):
            dept_data["code"] = dept_data["code"].strip().upper()

        return self.repo.create(db, obj_in=dept_data)

    def get_by_id(self, db: Session, dept_id: int, current_user: User) -> Department:
        dept = self.repo.get(db, dept_id)
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Department with ID {dept_id} not found.",
            )

        user_roles = {r.name for r in current_user.roles}
        is_admin_or_hr = (ROLE_SUPER_ADMIN in user_roles or ROLE_HR_ADMIN in user_roles)

        # Inactive department details are restricted to HR/SuperAdmin
        if not dept.is_active and not is_admin_or_hr:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Inactive department details are restricted to HR administrators.",
            )

        return dept

    def list_departments(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        is_active: Optional[bool] = None,
        current_user: Optional[User] = None,
    ) -> List[Department]:
        if current_user:
            user_roles = {r.name for r in current_user.roles}
            is_admin_or_hr = (ROLE_SUPER_ADMIN in user_roles or ROLE_HR_ADMIN in user_roles)

            # Prevent unauthorized users from querying inactive departments
            if is_active is False and not is_admin_or_hr:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: Inactive department records are restricted to HR administrators.",
                )

            # Default non-HR users to active departments only
            if is_active is None and not is_admin_or_hr:
                is_active = True

        return self.repo.list_departments(db, skip=skip, limit=limit, is_active=is_active)

    def update_department(
        self,
        db: Session,
        dept_id: int,
        obj_in: DepartmentUpdate,
        current_user: User,
    ) -> Department:
        user_roles = {r.name for r in current_user.roles}
        if ROLE_SUPER_ADMIN not in user_roles and ROLE_HR_ADMIN not in user_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Only HR administrators can modify departments.",
            )

        dept = self.repo.get(db, dept_id)
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Department with ID {dept_id} not found.",
            )

        # Check name uniqueness if modified
        if obj_in.name and obj_in.name != dept.name:
            existing = self.repo.get_by_name(db, obj_in.name)
            if existing and existing.id != dept.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Department with name '{obj_in.name}' already exists.",
                )

        # Check code uniqueness if modified
        if obj_in.code:
            norm_code = obj_in.code.strip().upper()
            if norm_code != dept.code:
                existing = self.repo.get_by_code(db, norm_code)
                if existing and existing.id != dept.id:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Department with code '{norm_code}' already exists.",
                    )

        # Check head_id validity if modified
        if obj_in.head_id is not None and obj_in.head_id != dept.head_id:
            head_emp = self.emp_repo.get(db, obj_in.head_id)
            if not head_emp:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Designated department head employee (ID {obj_in.head_id}) does not exist.",
                )
            if head_emp.employment_status != "ACTIVE":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Department head must be an ACTIVE employee.",
                )

        update_data = obj_in.model_dump(exclude_unset=True)
        if "code" in update_data and update_data["code"]:
            update_data["code"] = update_data["code"].strip().upper()

        return self.repo.update(db, db_obj=dept, obj_in=update_data)

    def update_status(
        self,
        db: Session,
        dept_id: int,
        is_active: bool,
        current_user: User,
    ) -> Department:
        user_roles = {r.name for r in current_user.roles}
        if ROLE_SUPER_ADMIN not in user_roles and ROLE_HR_ADMIN not in user_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Only HR administrators can change department status.",
            )

        dept = self.repo.get(db, dept_id)
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Department with ID {dept_id} not found.",
            )

        # If deactivating, prevent deactivation if active employees remain assigned
        if not is_active and dept.is_active:
            active_count = self.repo.count_active_employees(db, dept.id)
            if active_count > 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot deactivate department '{dept.name}' with {active_count} active assigned employee(s). Reassign employees before deactivation.",
                )

        dept.is_active = is_active
        try:
            db.commit()
            db.refresh(dept)
        except Exception:
            db.rollback()
            raise
        return dept

    def get_department_employees(
        self,
        db: Session,
        dept_id: int,
        current_user: User,
    ) -> List[EmployeeRead]:
        dept = self.repo.get(db, dept_id)
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Department with ID {dept_id} not found.",
            )

        user_roles = {r.name for r in current_user.roles}
        is_admin_or_hr = (ROLE_SUPER_ADMIN in user_roles or ROLE_HR_ADMIN in user_roles)

        if not dept.is_active and not is_admin_or_hr:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Inactive department records are restricted to HR administrators.",
            )

        allowed_ids = None

        if is_admin_or_hr or ROLE_FINANCE in user_roles or ROLE_IT_SUPPORT in user_roles:
            allowed_ids = None
        elif ROLE_MANAGER in user_roles:
            manager_emp = self.emp_repo.get_by_user_id(db, current_user.id)
            if not manager_emp:
                return []
            sub_ids = self.emp_repo.get_all_subordinate_ids(db, manager_emp.id)
            sub_ids.add(manager_emp.id)
            allowed_ids = sub_ids
        elif ROLE_EMPLOYEE in user_roles:
            emp = self.emp_repo.get_by_user_id(db, current_user.id)
            if not emp or emp.department_id != dept_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: Cannot view employees of other departments.",
                )
            allowed_ids = {emp.id}

        raw_employees = self.emp_repo.get_by_department(db, dept_id, allowed_employee_ids=allowed_ids)
        return [
            employee_service.sanitize_employee_for_user(emp, current_user)
            for emp in raw_employees
        ]


department_service = DepartmentService()
