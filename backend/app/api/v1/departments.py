from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.api.deps import get_current_active_user, require_roles, require_permissions
from app.models.user import User
from app.schemas.department import (
    DepartmentCreate,
    DepartmentUpdate,
    DepartmentRead,
    DepartmentStatusUpdate,
)
from app.schemas.employee import EmployeeRead
from app.services.department_service import department_service
from app.core.roles_data import ROLE_SUPER_ADMIN, ROLE_HR_ADMIN

router = APIRouter(prefix="/departments", tags=["Departments"])


@router.post(
    "/",
    response_model=DepartmentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new department",
)
def create_department(
    data: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)),
):
    return department_service.create_department(db, obj_in=data, current_user=current_user)


@router.get(
    "/",
    response_model=List[DepartmentRead],
    summary="List all departments with optional active status filter",
)
def list_departments(
    skip: int = 0,
    limit: int = 100,
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return department_service.list_departments(
        db,
        skip=skip if isinstance(skip, int) else 0,
        limit=limit if isinstance(limit, int) else 100,
        is_active=is_active if isinstance(is_active, bool) else None,
        current_user=current_user,
    )


@router.get(
    "/{department_id}",
    response_model=DepartmentRead,
    summary="Get department details by ID",
)
def get_department(
    department_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return department_service.get_by_id(db, dept_id=department_id, current_user=current_user)


@router.put(
    "/{department_id}",
    response_model=DepartmentRead,
    summary="Update department details",
)
def update_department(
    department_id: int,
    data: DepartmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)),
):
    return department_service.update_department(
        db, dept_id=department_id, obj_in=data, current_user=current_user
    )


@router.patch(
    "/{department_id}/status",
    response_model=DepartmentRead,
    summary="Activate or deactivate a department safely",
)
def update_department_status(
    department_id: int,
    data: DepartmentStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)),
):
    return department_service.update_status(
        db, dept_id=department_id, is_active=data.is_active, current_user=current_user
    )


@router.get(
    "/{department_id}/employees",
    response_model=List[EmployeeRead],
    summary="List employees belonging to a department",
)
def get_department_employees(
    department_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return department_service.get_department_employees(
        db, dept_id=department_id, current_user=current_user
    )
