from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.api.deps import (
    get_current_active_user,
    require_roles,
    require_permissions,
)
from app.models.user import User
from app.core.roles_data import (
    ROLE_SUPER_ADMIN,
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_EMPLOYEE,
)
from app.schemas.hr import (
    LeaveTypeCreate,
    LeaveTypeUpdate,
    LeaveTypeRead,
    LeaveBalanceCreate,
    LeaveBalanceAdjustment,
    LeaveBalanceRead,
    LeaveRequestCreate,
    LeaveRequestAction,
    LeaveRequestRead,
    AttendanceCheckInRequest,
    AttendanceCheckOutRequest,
    AttendanceRecordRead,
    CompanyHolidayCreate,
    CompanyHolidayUpdate,
    CompanyHolidayRead,
    ResignationSubmitRequest,
    ResignationReviewRequest,
    ResignationRequestRead,
    HRPolicyCreate,
    HRPolicyUpdate,
    HRPolicyRead,
)
from app.services.hr_service import (
    leave_service,
    attendance_service,
    holiday_service,
    resignation_service,
    policy_service,
)

router = APIRouter(prefix="/hr", tags=["HR Operations"])


# ============================================================================
# 1. LEAVE TYPE ENDPOINTS
# ============================================================================

@router.post(
    "/leave-types",
    response_model=LeaveTypeRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create leave type (HR/Admin)",
)
def create_leave_type(
    payload: LeaveTypeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_HR_ADMIN, ROLE_SUPER_ADMIN)),
):
    return leave_service.create_leave_type(db, payload, current_user)


@router.get(
    "/leave-types",
    response_model=List[LeaveTypeRead],
    summary="List leave types",
)
def list_leave_types(
    active_only: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return leave_service.list_leave_types(db, active_only=active_only)


@router.put(
    "/leave-types/{leave_type_id}",
    response_model=LeaveTypeRead,
    summary="Update leave type (HR/Admin)",
)
def update_leave_type(
    leave_type_id: int,
    payload: LeaveTypeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_HR_ADMIN, ROLE_SUPER_ADMIN)),
):
    return leave_service.update_leave_type(db, leave_type_id, payload, current_user)


# ============================================================================
# 2. LEAVE BALANCE ENDPOINTS
# ============================================================================

@router.post(
    "/leave-balances",
    response_model=LeaveBalanceRead,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
@router.post(
    "/leave-balances/allocate",
    response_model=LeaveBalanceRead,
    status_code=status.HTTP_201_CREATED,
    summary="Allocate leave balance to employee (HR/Admin)",
)
def allocate_leave_balance(
    payload: LeaveBalanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_HR_ADMIN, ROLE_SUPER_ADMIN)),
):
    return leave_service.allocate_balance(db, payload, current_user)


@router.post(
    "/leave-balances/{balance_id}/adjust",
    response_model=LeaveBalanceRead,
    summary="Adjust employee leave balance (HR/Admin)",
)
def adjust_leave_balance(
    balance_id: int,
    payload: LeaveBalanceAdjustment,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_HR_ADMIN, ROLE_SUPER_ADMIN)),
):
    return leave_service.adjust_balance(db, balance_id, payload, current_user)


@router.get(
    "/leave-balances/my-balances",
    response_model=List[LeaveBalanceRead],
    summary="Get caller's own leave balances",
)
def get_my_leave_balances(
    year: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not current_user.employee:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current user has no associated employee profile",
        )
    return leave_service.get_employee_balances(db, current_user.employee.id, year, current_user)


@router.get(
    "/leave-balances/employee/{employee_id}",
    response_model=List[LeaveBalanceRead],
    summary="Get leave balances for an employee (Scoped)",
)
def get_employee_leave_balances(
    employee_id: int,
    year: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return leave_service.get_employee_balances(db, employee_id, year, current_user)


# ============================================================================
# 3. LEAVE REQUEST ENDPOINTS
# ============================================================================

@router.post(
    "/leave-requests",
    response_model=LeaveRequestRead,
    status_code=status.HTTP_201_CREATED,
    summary="Apply for leave",
)
def apply_leave(
    payload: LeaveRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return leave_service.apply_leave(db, payload, current_user)


@router.get(
    "/leave-requests",
    response_model=List[LeaveRequestRead],
    summary="List leave requests (Role Scoped)",
)
def list_leave_requests(
    employee_id: Optional[int] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return leave_service.list_leave_requests(
        db, employee_id=employee_id, status_filter=status, current_user=current_user, skip=skip, limit=limit
    )


@router.get(
    "/leave-requests/{request_id}",
    response_model=LeaveRequestRead,
    summary="Get leave request details",
)
def get_leave_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    req = leave_service.request_repo.get_with_relations(db, request_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave request not found")
    # Verify access
    leave_service.list_leave_requests(db, employee_id=req.employee_id, status_filter=None, current_user=current_user)
    return req


@router.post(
    "/leave-requests/{request_id}/action",
    response_model=LeaveRequestRead,
    include_in_schema=False,
)
@router.patch(
    "/leave-requests/{request_id}/action",
    response_model=LeaveRequestRead,
    summary="Action leave request (Approve, Reject, or Cancel)",
)
def action_leave_request(
    request_id: int,
    action: LeaveRequestAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return leave_service.action_leave(db, request_id, action, current_user)


# ============================================================================
# 4. ATTENDANCE ENDPOINTS
# ============================================================================

@router.post(
    "/attendance/check-in",
    response_model=AttendanceRecordRead,
    status_code=status.HTTP_201_CREATED,
    summary="Daily attendance check-in",
)
def attendance_check_in(
    payload: Optional[AttendanceCheckInRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    notes = payload.notes if payload else None
    return attendance_service.check_in(db, notes, current_user)


@router.post(
    "/attendance/check-out",
    response_model=AttendanceRecordRead,
    summary="Daily attendance check-out",
)
def attendance_check_out(
    payload: Optional[AttendanceCheckOutRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    notes = payload.notes if payload else None
    return attendance_service.check_out(db, notes, current_user)


@router.get(
    "/attendance",
    response_model=List[AttendanceRecordRead],
    summary="List attendance records (Role Scoped)",
)
def list_attendance(
    employee_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return attendance_service.list_attendance(
        db,
        employee_id=employee_id,
        start_date=start_date,
        end_date=end_date,
        status_filter=status,
        current_user=current_user,
        skip=skip,
        limit=limit,
    )


# ============================================================================
# 5. COMPANY HOLIDAY ENDPOINTS
# ============================================================================

@router.post(
    "/holidays",
    response_model=CompanyHolidayRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create company holiday (HR/Admin)",
)
def create_holiday(
    payload: CompanyHolidayCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_HR_ADMIN, ROLE_SUPER_ADMIN)),
):
    return holiday_service.create_holiday(db, payload, current_user)


@router.get(
    "/holidays",
    response_model=List[CompanyHolidayRead],
    summary="List company holidays",
)
def list_holidays(
    year: Optional[int] = None,
    department_id: Optional[int] = None,
    is_active: Optional[bool] = True,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return holiday_service.list_holidays(
        db, year=year, department_id=department_id, is_active=is_active, skip=skip, limit=limit
    )


@router.put(
    "/holidays/{holiday_id}",
    response_model=CompanyHolidayRead,
    summary="Update company holiday (HR/Admin)",
)
def update_holiday(
    holiday_id: int,
    payload: CompanyHolidayUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_HR_ADMIN, ROLE_SUPER_ADMIN)),
):
    return holiday_service.update_holiday(db, holiday_id, payload, current_user)


@router.delete(
    "/holidays/{holiday_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete company holiday (HR/Admin)",
)
def delete_holiday(
    holiday_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_HR_ADMIN, ROLE_SUPER_ADMIN)),
):
    holiday_service.delete_holiday(db, holiday_id, current_user)


# ============================================================================
# 6. RESIGNATION ENDPOINTS
# ============================================================================

@router.post(
    "/resignations",
    response_model=ResignationRequestRead,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
@router.post(
    "/resignations/submit",
    response_model=ResignationRequestRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit employee resignation",
)
def submit_resignation(
    payload: ResignationSubmitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return resignation_service.submit_resignation(db, payload, current_user)


@router.get(
    "/resignations/my-resignation",
    response_model=ResignationRequestRead,
    summary="Get caller's resignation request",
)
def get_my_resignation(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not current_user.employee:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current user has no associated employee profile",
        )
    return resignation_service.get_resignation(db, current_user.employee.id, current_user)


@router.get(
    "/resignations/employee/{employee_id}",
    response_model=ResignationRequestRead,
    summary="Get employee resignation (Scoped)",
)
def get_employee_resignation(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return resignation_service.get_resignation(db, employee_id, current_user)


@router.get(
    "/resignations",
    response_model=List[ResignationRequestRead],
    summary="List resignations (Manager or HR Admin)",
)
def list_resignations(
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return resignation_service.list_resignations(
        db, status_filter=status, current_user=current_user, skip=skip, limit=limit
    )


@router.post(
    "/resignations/{resignation_id}/review",
    response_model=ResignationRequestRead,
    include_in_schema=False,
)
@router.patch(
    "/resignations/{resignation_id}/review",
    response_model=ResignationRequestRead,
    summary="Review resignation (Manager / HR Admin)",
)
def review_resignation(
    resignation_id: int,
    payload: ResignationReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return resignation_service.review_resignation(db, resignation_id, payload, current_user)


# ============================================================================
# 7. HR POLICY ENDPOINTS
# ============================================================================

@router.post(
    "/policies",
    response_model=HRPolicyRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create HR policy (HR/Admin)",
)
def create_policy(
    payload: HRPolicyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_HR_ADMIN, ROLE_SUPER_ADMIN)),
):
    return policy_service.create_policy(db, payload, current_user)


@router.get(
    "/policies",
    response_model=List[HRPolicyRead],
    summary="List HR policies",
)
def list_policies(
    category: Optional[str] = None,
    is_active: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return policy_service.list_policies(
        db, category=category, is_active=is_active, current_user=current_user, skip=skip, limit=limit
    )


@router.get(
    "/policies/{policy_id}",
    response_model=HRPolicyRead,
    summary="Get HR policy details",
)
def get_policy(
    policy_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return policy_service.get_policy(db, policy_id, current_user)


@router.put(
    "/policies/{policy_id}",
    response_model=HRPolicyRead,
    summary="Update HR policy (HR/Admin)",
)
def update_policy(
    policy_id: int,
    payload: HRPolicyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_HR_ADMIN, ROLE_SUPER_ADMIN)),
):
    return policy_service.update_policy(db, policy_id, payload, current_user)
