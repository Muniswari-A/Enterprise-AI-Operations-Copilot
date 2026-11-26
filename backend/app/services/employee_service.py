from typing import Optional, List, Tuple, Set
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.user import User
from app.repositories.employee_repository import employee_repository
from app.repositories.department_repository import department_repository
from app.repositories.user_repository import user_repository
from app.repositories.hr_repository import hr_audit_log_repository
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeUpdate,
    EmployeeRead,
    EmployeeSelfUpdate,
)
from app.core.roles_data import (
    ROLE_SUPER_ADMIN,
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_EMPLOYEE,
    ROLE_FINANCE,
    ROLE_IT_SUPPORT,
)


class EmployeeService:
    def __init__(self):
        self.repo = employee_repository
        self.dept_repo = department_repository
        self.user_repo = user_repository

    def check_reporting_cycle(self, db: Session, employee_id: int, proposed_manager_id: int) -> bool:
        """
        Check if assigning proposed_manager_id as employee_id's reporting manager
        creates a direct or multi-level circular reporting loop.
        """
        if employee_id == proposed_manager_id:
            return True

        # 1. Check if proposed_manager is already a direct or indirect subordinate
        subordinate_ids = self.repo.get_all_subordinate_ids(db, employee_id)
        if proposed_manager_id in subordinate_ids:
            return True

        # 2. Traverse upward from proposed_manager_id to detect any cycle reaching employee_id
        visited: Set[int] = {employee_id}
        current_id: Optional[int] = proposed_manager_id
        while current_id is not None:
            if current_id in visited:
                return True
            visited.add(current_id)
            mgr_emp = self.repo.get(db, current_id)
            if not mgr_emp:
                break
            current_id = mgr_emp.reporting_manager_id

        return False

    def sanitize_employee_for_user(self, emp: Employee, current_user: User) -> EmployeeRead:
        """
        Apply field-level role-based sanitization without mutating ORM models.
        - Finance: No access to personal phone.
        - IT Support: No access to joining_date or employment_type.
        - Employee: Full access to own profile; other profiles blocked at service level.
        - Super Admin / HR Admin: Full access.
        """
        read_obj = EmployeeRead.model_validate(emp)
        user_roles = {r.name for r in current_user.roles}
        is_self = (emp.user_id == current_user.id)
        is_admin_or_hr = (ROLE_SUPER_ADMIN in user_roles or ROLE_HR_ADMIN in user_roles)

        if not is_admin_or_hr and not is_self:
            has_finance = ROLE_FINANCE in user_roles
            has_it = ROLE_IT_SUPPORT in user_roles

            # If user has Finance role and not IT Support, redact personal contact phone
            if has_finance and not has_it:
                read_obj.phone = None

            # If user has IT Support role and not Finance, redact payroll/contract details
            if has_it and not has_finance:
                read_obj.joining_date = None
                read_obj.employment_type = None

        return read_obj

    def create_employee(self, db: Session, obj_in: EmployeeCreate, current_user: User) -> EmployeeRead:
        # Enforce RBAC in service layer
        user_roles = {r.name for r in current_user.roles}
        if ROLE_SUPER_ADMIN not in user_roles and ROLE_HR_ADMIN not in user_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Only HR administrators can create employee profiles.",
            )

        # 1. Validate Target User
        target_user = self.user_repo.get(db, obj_in.user_id)
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with ID {obj_in.user_id} does not exist.",
            )

        # 2. Check 1-to-1 User-to-Employee constraint
        existing_emp = self.repo.get_by_user_id(db, obj_in.user_id)
        if existing_emp:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User {obj_in.user_id} already has an associated employee profile (Code: {existing_emp.employee_code}).",
            )

        # 3. Validate unique employee_code
        norm_code = obj_in.employee_code.strip().upper()
        if self.repo.get_by_code(db, norm_code):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Employee code '{norm_code}' is already assigned to another employee.",
            )

        # 4. Validate Department
        if obj_in.department_id is not None:
            dept = self.dept_repo.get(db, obj_in.department_id)
            if not dept:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Department with ID {obj_in.department_id} does not exist.",
                )
            if not dept.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot assign employee to inactive department '{dept.name}'.",
                )

        # 5. Validate Reporting Manager
        if obj_in.reporting_manager_id is not None:
            mgr = self.repo.get(db, obj_in.reporting_manager_id)
            if not mgr:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Reporting manager with ID {obj_in.reporting_manager_id} does not exist.",
                )
            if mgr.employment_status != "ACTIVE":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Reporting manager must be an ACTIVE employee.",
                )

        # 6. Normalize and assemble payload
        data = obj_in.model_dump()
        data["employee_code"] = norm_code

        # Sync full_name / first_name / last_name
        first_name = data.get("first_name")
        last_name = data.get("last_name")
        full_name = data.get("full_name")

        if not full_name:
            full_name = f"{first_name or ''} {last_name or ''}".strip()
            if not full_name:
                full_name = f"Employee {norm_code}"
            data["full_name"] = full_name
        elif not first_name and not last_name:
            parts = full_name.split(" ", 1)
            data["first_name"] = parts[0]
            data["last_name"] = parts[1] if len(parts) > 1 else ""

        # Default work_email to user email if omitted
        if not data.get("work_email"):
            data["work_email"] = target_user.email

        created_emp = self.repo.create(db, obj_in=data)
        # Log employee creation in audit trail
        try:
            hr_audit_log_repository.log(
                db,
                entity_type="EMPLOYEE",
                entity_id=created_emp.id,
                action="CREATE",
                actor_user_id=current_user.id,
                details=f"Created employee profile {created_emp.employee_code} ({created_emp.full_name})",
            )
        except Exception:
            pass

        loaded = self.repo.get_with_relations(db, created_emp.id) or created_emp
        return self.sanitize_employee_for_user(loaded, current_user)

    def get_by_id(self, db: Session, employee_id: int, current_user: User) -> EmployeeRead:
        emp = self.repo.get_with_relations(db, employee_id)
        if not emp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Employee with ID {employee_id} not found.",
            )

        user_roles = {r.name for r in current_user.roles}

        # SUPER_ADMIN and HR_ADMIN have global access
        if ROLE_SUPER_ADMIN in user_roles or ROLE_HR_ADMIN in user_roles:
            return self.sanitize_employee_for_user(emp, current_user)

        # Finance and IT Support have operational read access with field-level redaction
        if ROLE_FINANCE in user_roles or ROLE_IT_SUPPORT in user_roles:
            return self.sanitize_employee_for_user(emp, current_user)

        # Manager can access self and reporting hierarchy
        if ROLE_MANAGER in user_roles:
            if emp.user_id == current_user.id:
                return self.sanitize_employee_for_user(emp, current_user)
            mgr_emp = self.repo.get_by_user_id(db, current_user.id)
            if mgr_emp:
                sub_ids = self.repo.get_all_subordinate_ids(db, mgr_emp.id)
                if emp.id in sub_ids:
                    return self.sanitize_employee_for_user(emp, current_user)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Manager can only access subordinate employee profiles.",
            )

        # Employee can only view own profile
        if emp.user_id == current_user.id:
            return self.sanitize_employee_for_user(emp, current_user)

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Cannot access other employee profiles.",
        )

    def get_me(self, db: Session, current_user: User) -> EmployeeRead:
        emp = self.repo.get_by_user_id(db, current_user.id)
        if not emp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No employee profile associated with the current user account.",
            )
        loaded = self.repo.get_with_relations(db, emp.id) or emp
        return self.sanitize_employee_for_user(loaded, current_user)

    def list_unlinked_users(self, db: Session, current_user: User) -> List[User]:
        user_roles = {r.name for r in current_user.roles}
        if ROLE_SUPER_ADMIN not in user_roles and ROLE_HR_ADMIN not in user_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Only HR administrators can view unlinked user accounts.",
            )

        linked_user_ids = db.query(Employee.user_id).filter(Employee.user_id.isnot(None))
        unlinked = (
            db.query(User)
            .filter(User.is_active.is_(True), User.id.notin_(linked_user_ids))
            .order_by(User.email.asc())
            .all()
        )
        return unlinked

    def list_employees(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        department_id: Optional[int] = None,
        employment_status: Optional[str] = None,
        designation: Optional[str] = None,
        current_user: Optional[User] = None,
    ) -> Tuple[List[EmployeeRead], int]:
        allowed_ids: Optional[Set[int]] = None

        if current_user:
            user_roles = {r.name for r in current_user.roles}
            if ROLE_SUPER_ADMIN in user_roles or ROLE_HR_ADMIN in user_roles:
                allowed_ids = None
            elif ROLE_FINANCE in user_roles or ROLE_IT_SUPPORT in user_roles:
                allowed_ids = None
            elif ROLE_MANAGER in user_roles:
                mgr_emp = self.repo.get_by_user_id(db, current_user.id)
                if not mgr_emp:
                    return [], 0
                sub_ids = self.repo.get_all_subordinate_ids(db, mgr_emp.id)
                sub_ids.add(mgr_emp.id)
                allowed_ids = sub_ids
            elif ROLE_EMPLOYEE in user_roles:
                emp = self.repo.get_by_user_id(db, current_user.id)
                if not emp:
                    return [], 0
                allowed_ids = {emp.id}

        items, total = self.repo.filter_and_paginate(
            db=db,
            skip=skip,
            limit=limit,
            search=search,
            department_id=department_id,
            employment_status=employment_status,
            designation=designation,
            allowed_employee_ids=allowed_ids,
        )

        sanitized_items = [
            self.sanitize_employee_for_user(item, current_user) if current_user else EmployeeRead.model_validate(item)
            for item in items
        ]
        return sanitized_items, total

    def update_employee(
        self,
        db: Session,
        employee_id: int,
        obj_in: EmployeeUpdate,
        current_user: User,
    ) -> EmployeeRead:
        emp = self.repo.get(db, employee_id)
        if not emp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Employee with ID {employee_id} not found.",
            )

        user_roles = {r.name for r in current_user.roles}
        is_hr_or_super = (ROLE_SUPER_ADMIN in user_roles or ROLE_HR_ADMIN in user_roles)

        # Field validation based on role
        if not is_hr_or_super:
            # Check if this is the employee themselves
            if emp.user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: You do not have permission to modify this employee record.",
                )

            # Normal employee can ONLY update permitted personal fields
            restricted_fields = [
                "department_id",
                "designation",
                "reporting_manager_id",
                "employment_type",
                "employment_status",
                "joining_date",
                "work_email",
            ]
            update_dict = obj_in.model_dump(exclude_unset=True)
            for field in restricted_fields:
                if field in update_dict and update_dict[field] is not None:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=f"Field '{field}' cannot be modified by employees. Contact HR.",
                    )

        update_data = obj_in.model_dump(exclude_unset=True)

        # Validate department change
        if "department_id" in update_data and update_data["department_id"] is not None:
            new_dept_id = update_data["department_id"]
            if new_dept_id != emp.department_id:
                dept = self.dept_repo.get(db, new_dept_id)
                if not dept:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Department with ID {new_dept_id} does not exist.",
                    )
                if not dept.is_active:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Cannot assign employee to inactive department '{dept.name}'.",
                    )

        # Validate reporting manager change and detect cycles
        if "reporting_manager_id" in update_data and update_data["reporting_manager_id"] is not None:
            new_mgr_id = update_data["reporting_manager_id"]
            if self.check_reporting_cycle(db, emp.id, new_mgr_id):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Circular reporting relationship detected: An employee cannot report to themselves or their subordinates.",
                )
            if new_mgr_id != emp.reporting_manager_id:
                mgr = self.repo.get(db, new_mgr_id)
                if not mgr:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Reporting manager with ID {new_mgr_id} does not exist.",
                    )
                if mgr.employment_status != "ACTIVE":
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Reporting manager must be an ACTIVE employee.",
                    )

        # Sync full_name if first_name or last_name updated
        if "first_name" in update_data or "last_name" in update_data:
            fn = update_data.get("first_name", emp.first_name)
            ln = update_data.get("last_name", emp.last_name)
            update_data["full_name"] = f"{fn or ''} {ln or ''}".strip() or emp.full_name

        updated_emp = self.repo.update(db, db_obj=emp, obj_in=update_data)
        # Log employee update in audit trail
        try:
            hr_audit_log_repository.log(
                db,
                entity_type="EMPLOYEE",
                entity_id=updated_emp.id,
                action="UPDATE",
                actor_user_id=current_user.id,
                details=f"Updated employee {updated_emp.employee_code} fields: {', '.join(list(update_data.keys()))}",
            )
        except Exception:
            pass

        loaded = self.repo.get_with_relations(db, updated_emp.id) or updated_emp
        return self.sanitize_employee_for_user(loaded, current_user)

    def update_status(
        self,
        db: Session,
        employee_id: int,
        new_status: str,
        current_user: User,
    ) -> EmployeeRead:
        # Enforce RBAC in service layer
        user_roles = {r.name for r in current_user.roles}
        if ROLE_SUPER_ADMIN not in user_roles and ROLE_HR_ADMIN not in user_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Only HR administrators can change employee status.",
            )

        emp = self.repo.get(db, employee_id)
        if not emp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Employee with ID {employee_id} not found.",
            )

        emp.employment_status = new_status.strip().upper()
        try:
            db.commit()
            db.refresh(emp)
        except Exception:
            db.rollback()
            raise

        loaded = self.repo.get_with_relations(db, emp.id) or emp
        return self.sanitize_employee_for_user(loaded, current_user)


employee_service = EmployeeService()
