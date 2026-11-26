from typing import Optional, List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.api.deps import get_current_active_user, require_roles
from app.models.user import User
from app.schemas.user import UserRead
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeUpdate,
    EmployeeRead,
    EmployeeStatusUpdate,
    EmployeePagination,
)
from app.services.employee_service import employee_service
from app.core.roles_data import ROLE_SUPER_ADMIN, ROLE_HR_ADMIN

router = APIRouter(prefix="/employees", tags=["Employees"])


@router.post(
    "/",
    response_model=EmployeeRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new employee profile",
)
def create_employee(
    data: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)),
):
    return employee_service.create_employee(db, obj_in=data, current_user=current_user)


@router.get(
    "/",
    response_model=EmployeePagination,
    summary="List employees with pagination, search, and filters",
)
def list_employees(
    skip: int = 0,
    limit: int = 50,
    search: Optional[str] = None,
    department_id: Optional[int] = None,
    employment_status: Optional[str] = None,
    designation: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    items, total = employee_service.list_employees(
        db=db,
        skip=skip if isinstance(skip, int) else 0,
        limit=limit if isinstance(limit, int) else 50,
        search=search if isinstance(search, str) else None,
        department_id=department_id if isinstance(department_id, int) else None,
        employment_status=employment_status if isinstance(employment_status, str) else None,
        designation=designation if isinstance(designation, str) else None,
        current_user=current_user,
    )
    return EmployeePagination(
        items=items,
        total=total,
        skip=skip if isinstance(skip, int) else 0,
        limit=limit if isinstance(limit, int) else 50,
    )


@router.get(
    "/me",
    response_model=EmployeeRead,
    summary="Get authenticated user's own employee profile",
)
def get_my_employee_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return employee_service.get_me(db, current_user=current_user)


@router.get(
    "/unlinked-users",
    response_model=List[UserRead],
    summary="List registered user accounts not currently linked to an employee profile",
)
def list_unlinked_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)),
):
    return employee_service.list_unlinked_users(db, current_user=current_user)


@router.get(
    "/{employee_id}",
    response_model=EmployeeRead,
    summary="Get employee profile by ID (enforces row-level RBAC)",
)
def get_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return employee_service.get_by_id(db, employee_id=employee_id, current_user=current_user)


@router.put(
    "/{employee_id}",
    response_model=EmployeeRead,
    summary="Update employee details (subject to role permissions and field restrictions)",
)
def update_employee(
    employee_id: int,
    data: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return employee_service.update_employee(
        db, employee_id=employee_id, obj_in=data, current_user=current_user
    )


@router.patch(
    "/{employee_id}/status",
    response_model=EmployeeRead,
    summary="Update employee employment status (deactivate without deletion)",
)
def update_employee_status(
    employee_id: int,
    data: EmployeeStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)),
):
    return employee_service.update_status(
        db, employee_id=employee_id, new_status=data.employment_status, current_user=current_user
    )
