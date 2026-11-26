import json
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Optional, List, Set, Tuple
from fastapi import HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.hr import (
    LeaveType,
    LeaveBalance,
    LeaveRequest,
    LeaveTransaction,
    AttendanceRecord,
    CompanyHoliday,
    ResignationRequest,
    HRPolicy,
    HRAuditLog,
)
from app.models.employee import Employee
from app.models.user import User
from app.models.role import Role
from app.services.notification_service import notification_service
from app.repositories.hr_repository import (
    leave_type_repository,
    leave_balance_repository,
    leave_request_repository,
    leave_transaction_repository,
    attendance_repository,
    holiday_repository,
    resignation_repository,
    policy_repository,
    hr_audit_log_repository,
)
from app.repositories.employee_repository import employee_repository
from app.schemas.hr import (
    LeaveTypeCreate,
    LeaveTypeUpdate,
    LeaveBalanceCreate,
    LeaveBalanceAdjustment,
    LeaveRequestCreate,
    LeaveRequestAction,
    CompanyHolidayCreate,
    CompanyHolidayUpdate,
    ResignationSubmitRequest,
    ResignationReviewRequest,
    HRPolicyCreate,
    HRPolicyUpdate,
)
from app.core.roles_data import (
    ROLE_SUPER_ADMIN,
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_EMPLOYEE,
)


def _get_user_roles(user: User) -> Set[str]:
    return {role.name for role in user.roles}


def _is_admin_or_hr(user: User) -> bool:
    roles = _get_user_roles(user)
    return ROLE_SUPER_ADMIN in roles or ROLE_HR_ADMIN in roles


def _get_caller_employee(db: Session, user: User) -> Employee:
    emp = employee_repository.get_by_user_id(db, user.id)
    if not emp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User does not have an associated employee profile",
        )
    return emp


# ============================================================================
# 1. LEAVE MANAGEMENT SERVICE
# ============================================================================

class LeaveService:
    def __init__(self):
        self.type_repo = leave_type_repository
        self.balance_repo = leave_balance_repository
        self.request_repo = leave_request_repository
        self.tx_repo = leave_transaction_repository
        self.emp_repo = employee_repository

    # --- Leave Types ---
    def create_leave_type(self, db: Session, data: LeaveTypeCreate, current_user: User) -> LeaveType:
        if not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR Admin or Super Admin can create leave types",
            )
        if self.type_repo.get_by_code(db, data.code):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Leave type with code '{data.code}' already exists",
            )
        if self.type_repo.get_by_name(db, data.name):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Leave type with name '{data.name}' already exists",
            )
        return self.type_repo.create(db, obj_in=data)

    def list_leave_types(self, db: Session, active_only: bool = True) -> List[LeaveType]:
        if active_only:
            return self.type_repo.list_active(db)
        return self.type_repo.get_multi(db)

    def update_leave_type(
        self, db: Session, leave_type_id: int, data: LeaveTypeUpdate, current_user: User
    ) -> LeaveType:
        if not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR Admin or Super Admin can update leave types",
            )
        leave_type = self.type_repo.get(db, leave_type_id)
        if not leave_type:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave type not found")

        update_dict = data.model_dump(exclude_unset=True)
        if "code" in update_dict and update_dict["code"] != leave_type.code:
            existing = self.type_repo.get_by_code(db, update_dict["code"])
            if existing and existing.id != leave_type.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Leave type with code '{update_dict['code']}' already exists",
                )
        if "name" in update_dict and update_dict["name"] != leave_type.name:
            existing = self.type_repo.get_by_name(db, update_dict["name"])
            if existing and existing.id != leave_type.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Leave type with name '{update_dict['name']}' already exists",
                )

        return self.type_repo.update(db, db_obj=leave_type, obj_in=update_dict)

    # --- Leave Balances & Ledger ---
    def allocate_balance(
        self, db: Session, data: LeaveBalanceCreate, current_user: User
    ) -> LeaveBalance:
        if not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR Admin or Super Admin can allocate leave balances",
            )
        emp = self.emp_repo.get(db, data.employee_id)
        if not emp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

        leave_type = self.type_repo.get(db, data.leave_type_id)
        if not leave_type or not leave_type.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Active leave type not found")

        existing = self.balance_repo.get_by_employee_and_type(
            db, data.employee_id, data.leave_type_id, data.year
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Leave balance already exists for employee {data.employee_id}, type {data.leave_type_id}, year {data.year}",
            )

        balance = LeaveBalance(
            employee_id=data.employee_id,
            leave_type_id=data.leave_type_id,
            year=data.year,
            allocated_days=data.allocated_days,
            carried_forward_days=data.carried_forward_days,
            used_days=0.0,
            pending_days=0.0,
        )
        db.add(balance)
        db.flush()

        # Ledger transaction for initial allocation
        tx = LeaveTransaction(
            balance_id=balance.id,
            employee_id=data.employee_id,
            transaction_type="ALLOCATION",
            days=data.allocated_days + data.carried_forward_days,
            previous_balance=0.0,
            new_balance=balance.available_days,
            remarks=f"Initial allocation for year {data.year}",
            acted_by_user_id=current_user.id,
        )
        db.add(tx)
        hr_audit_log_repository.log(
            db,
            entity_type="LEAVE_BALANCE",
            entity_id=balance.id,
            action="ALLOCATION",
            actor_user_id=current_user.id,
            details=f"Allocated {data.allocated_days} days (+{data.carried_forward_days} CF) for year {data.year}",
        )
        db.commit()
        db.refresh(balance)
        return balance

    def adjust_balance(
        self, db: Session, balance_id: int, adjustment: LeaveBalanceAdjustment, current_user: User
    ) -> LeaveBalance:
        if not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR Admin or Super Admin can adjust leave balances",
            )
        balance = self.balance_repo.get(db, balance_id)
        if not balance:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave balance not found")

        prev_available = balance.available_days
        new_allocated = balance.allocated_days + adjustment.days
        if new_allocated < 0.0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Adjustment would result in negative allocated days",
            )
        if (prev_available + adjustment.days) < 0.0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Adjustment would result in negative available leave days",
            )

        balance.allocated_days = new_allocated
        db.flush()

        tx = LeaveTransaction(
            balance_id=balance.id,
            employee_id=balance.employee_id,
            transaction_type="ADJUSTMENT",
            days=adjustment.days,
            previous_balance=prev_available,
            new_balance=balance.available_days,
            remarks=adjustment.remarks or "Manual balance adjustment",
            acted_by_user_id=current_user.id,
        )
        db.add(tx)
        hr_audit_log_repository.log(
            db,
            entity_type="LEAVE_BALANCE",
            entity_id=balance.id,
            action="ADJUSTMENT",
            actor_user_id=current_user.id,
            details=f"Adjusted balance by {adjustment.days} days. Remarks: {adjustment.remarks or 'None'}",
        )
        db.commit()
        db.refresh(balance)
        return balance

    def get_employee_balances(
        self, db: Session, employee_id: int, year: Optional[int], current_user: User
    ) -> List[LeaveBalance]:
        emp = self.emp_repo.get(db, employee_id)
        if not emp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

        is_self = (emp.user_id == current_user.id)
        if not is_self and not _is_admin_or_hr(current_user):
            caller_emp = employee_repository.get_by_user_id(db, current_user.id)
            if not caller_emp:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
            subordinates = employee_repository.get_all_subordinate_ids(db, caller_emp.id)
            if employee_id not in subordinates:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Managers can only view leave balances of their reporting subordinates",
                )

        return self.balance_repo.list_for_employee(db, employee_id, year)

    # --- Leave Requests ---
    def apply_leave(
        self, db: Session, data: LeaveRequestCreate, current_user: User
    ) -> LeaveRequest:
        caller_emp = _get_caller_employee(db, current_user)

        if data.start_date > data.end_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Leave start date cannot be after end date",
            )

        settings = get_settings()
        curr = data.start_date
        days_count = 0.0
        while curr <= data.end_date:
            is_weekend = (curr.weekday() >= 5)  # 5=Sat, 6=Sun
            if settings.LEAVE_EXCLUDE_WEEKENDS and is_weekend:
                curr += timedelta(days=1)
                continue
            if settings.LEAVE_EXCLUDE_HOLIDAYS:
                holiday = holiday_repository.get_by_date_and_dept(db, curr, caller_emp.department_id)
                if not holiday and caller_emp.department_id is not None:
                    holiday = holiday_repository.get_by_date_and_dept(db, curr, None)
                if holiday and holiday.is_active:
                    curr += timedelta(days=1)
                    continue
            days_count += 1.0
            curr += timedelta(days=1)

        if days_count <= 0.0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected leave duration contains no working days (all dates fall on configured weekends or company holidays)",
            )

        # Check overlapping requests
        overlap = self.request_repo.check_overlapping(
            db, caller_emp.id, data.start_date, data.end_date
        )
        if overlap:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Leave request overlaps with existing {overlap.status} request from {overlap.start_date} to {overlap.end_date}",
            )

        # Check leave type active
        leave_type = self.type_repo.get(db, data.leave_type_id)
        if not leave_type or not leave_type.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected leave type does not exist or is inactive",
            )

        # Check leave balance
        year = data.start_date.year
        balance = self.balance_repo.get_by_employee_and_type(
            db, caller_emp.id, data.leave_type_id, year
        )
        if not balance:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"No leave balance allocated for type '{leave_type.name}' in year {year}",
            )

        if balance.available_days < days_count:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient leave balance: requested {days_count} days, available {balance.available_days} days",
            )

        # Reserve balance in pending_days
        balance.pending_days += days_count
        db.flush()

        req = LeaveRequest(
            employee_id=caller_emp.id,
            leave_type_id=data.leave_type_id,
            start_date=data.start_date,
            end_date=data.end_date,
            days_count=days_count,
            reason=data.reason,
            status="PENDING",
        )
        db.add(req)
        db.flush()
        hr_audit_log_repository.log(
            db,
            entity_type="LEAVE_REQUEST",
            entity_id=req.id,
            action="SUBMITTED",
            actor_user_id=current_user.id,
            details=f"Applied for {days_count} days leave ({data.start_date} to {data.end_date})",
        )
        db.commit()
        db.refresh(req)
        # Notify reporting manager if present
        if caller_emp.reporting_manager_id:
            try:
                mgr = self.emp_repo.get(db, caller_emp.reporting_manager_id)
                if mgr and mgr.user_id:
                    notification_service.create_notification(
                        db=db,
                        user_id=mgr.user_id,
                        title="New Leave Request",
                        message=f"{caller_emp.full_name} applied for {days_count} day(s) of leave ({data.start_date} to {data.end_date}).",
                        category="LEAVE",
                        priority="NORMAL",
                        reference_type="LEAVE_REQUEST",
                        reference_id=req.id,
                    )
            except Exception:
                pass
        return req

    def action_leave(
        self, db: Session, request_id: int, action: LeaveRequestAction, current_user: User
    ) -> LeaveRequest:
        req = self.request_repo.get_with_relations(db, request_id)
        if not req:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave request not found")

        target_status = action.status.strip().upper()
        if target_status not in ["APPROVED", "REJECTED", "CANCELLED"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Action status must be APPROVED, REJECTED, or CANCELLED",
            )

        emp = req.employee
        is_self = (emp.user_id == current_user.id)
        is_admin_hr = _is_admin_or_hr(current_user)

        # 1. CANCELLATION WORKFLOW
        if target_status == "CANCELLED":
            # Requester (employee) or HR/Admin can cancel
            if not is_self and not is_admin_hr:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only the applicant or HR Admin can cancel a leave request",
                )
            if req.status in ["REJECTED", "CANCELLED"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot cancel a request that is already {req.status}",
                )

            prior_status = req.status
            now_utc = datetime.now(timezone.utc)

            # Atomic status update protecting against concurrent cancellations
            stmt = (
                update(LeaveRequest)
                .where(LeaveRequest.id == request_id, LeaveRequest.status.in_(["PENDING", "APPROVED"]))
                .values(status="CANCELLED", action_by_user_id=current_user.id, action_at=now_utc)
            )
            res = db.execute(stmt)
            if res.rowcount == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot cancel leave request #{request_id}: request is already {req.status}",
                )

            balance = self.balance_repo.get_by_employee_and_type(
                db, req.employee_id, req.leave_type_id, req.start_date.year
            )

            if prior_status == "PENDING":
                if balance:
                    balance.pending_days = max(0.0, balance.pending_days - req.days_count)
            elif prior_status == "APPROVED":
                # Reverse deduction
                if balance:
                    prev_bal = balance.available_days
                    balance.used_days = max(0.0, balance.used_days - req.days_count)
                    db.flush()
                    tx = LeaveTransaction(
                        balance_id=balance.id,
                        employee_id=balance.employee_id,
                        transaction_type="REVERSAL",
                        days=req.days_count,
                        previous_balance=prev_bal,
                        new_balance=balance.available_days,
                        reference_id=req.id,
                        remarks=f"Leave request #{req.id} cancelled after approval",
                        acted_by_user_id=current_user.id,
                    )
                    db.add(tx)

            hr_audit_log_repository.log(
                db,
                entity_type="LEAVE_REQUEST",
                entity_id=req.id,
                action="CANCELLED",
                actor_user_id=current_user.id,
                details=f"Cancelled leave request #{req.id} (previously {prior_status})",
            )
            req.status = "CANCELLED"
            req.action_by_user_id = current_user.id
            req.action_at = now_utc
            db.commit()
            db.refresh(req)
            return req

        # 2. APPROVAL / REJECTION WORKFLOW
        # Rule: Employees cannot approve/reject their own leave
        if is_self:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Employees cannot approve or reject their own leave requests",
            )

        # Rule: Must be PENDING to approve or reject
        if req.status != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot action a leave request that is already {req.status}",
            )

        # Authorization: Must be HR/Admin or authorized reporting manager
        if not is_admin_hr:
            caller_emp = employee_repository.get_by_user_id(db, current_user.id)
            if not caller_emp:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
            subordinates = employee_repository.get_all_subordinate_ids(db, caller_emp.id)
            if req.employee_id not in subordinates:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Managers can only action leave requests for their reporting subordinates",
                )

        balance = self.balance_repo.get_by_employee_and_type(
            db, req.employee_id, req.leave_type_id, req.start_date.year
        )
        now_utc = datetime.now(timezone.utc)

        if target_status == "APPROVED":
            if not balance:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Leave balance not found for deduction",
                )

            # Atomic conditional update on leave request status from PENDING to APPROVED
            stmt = (
                update(LeaveRequest)
                .where(LeaveRequest.id == request_id, LeaveRequest.status == "PENDING")
                .values(
                    status="APPROVED",
                    action_by_user_id=current_user.id,
                    action_at=now_utc,
                    rejection_reason=None,
                )
            )
            res = db.execute(stmt)
            if res.rowcount == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot approve leave request #{request_id}: request is not in PENDING status or has already been actioned",
                )

            # Release pending and add to used
            # Mathematical consistency: previous_balance is true balance before deducting
            prev_available = balance.available_days + req.days_count
            balance.pending_days = max(0.0, balance.pending_days - req.days_count)
            balance.used_days += req.days_count
            db.flush()

            # Record ledger deduction
            tx = LeaveTransaction(
                balance_id=balance.id,
                employee_id=balance.employee_id,
                transaction_type="DEDUCTION",
                days=-req.days_count,
                previous_balance=prev_available,
                new_balance=balance.available_days,
                reference_id=req.id,
                remarks=f"Leave request #{req.id} approved",
                acted_by_user_id=current_user.id,
            )
            db.add(tx)
            hr_audit_log_repository.log(
                db,
                entity_type="LEAVE_REQUEST",
                entity_id=req.id,
                action="APPROVED",
                actor_user_id=current_user.id,
                details=f"Approved leave of {req.days_count} days from {req.start_date} to {req.end_date}",
            )

            req.status = "APPROVED"
            req.action_by_user_id = current_user.id
            req.action_at = now_utc
            req.rejection_reason = None

        elif target_status == "REJECTED":
            if not action.rejection_reason or not action.rejection_reason.strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Rejection reason is required when rejecting a leave request",
                )

            stmt = (
                update(LeaveRequest)
                .where(LeaveRequest.id == request_id, LeaveRequest.status == "PENDING")
                .values(
                    status="REJECTED",
                    action_by_user_id=current_user.id,
                    action_at=now_utc,
                    rejection_reason=action.rejection_reason.strip(),
                )
            )
            res = db.execute(stmt)
            if res.rowcount == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot reject leave request #{request_id}: request is not in PENDING status or has already been actioned",
                )

            if balance:
                balance.pending_days = max(0.0, balance.pending_days - req.days_count)

            hr_audit_log_repository.log(
                db,
                entity_type="LEAVE_REQUEST",
                entity_id=req.id,
                action="REJECTED",
                actor_user_id=current_user.id,
                details=f"Rejected: {action.rejection_reason.strip()}",
            )

            req.status = "REJECTED"
            req.action_by_user_id = current_user.id
            req.action_at = now_utc
            req.rejection_reason = action.rejection_reason.strip()

        db.commit()
        db.refresh(req)
        # Notify applicant employee about leave decision
        try:
            notification_service.create_notification(
                db=db,
                user_id=emp.user_id,
                title=f"Leave Request {target_status}",
                message=f"Your leave request for {req.days_count} day(s) from {req.start_date} to {req.end_date} has been {target_status.lower()}.",
                category="LEAVE",
                priority="HIGH" if target_status == "REJECTED" else "NORMAL",
                reference_type="LEAVE_REQUEST",
                reference_id=req.id,
            )
        except Exception:
            pass
        return req

    def list_leave_requests(
        self,
        db: Session,
        employee_id: Optional[int],
        status_filter: Optional[str],
        current_user: User,
        skip: int = 0,
        limit: int = 100,
    ) -> List[LeaveRequest]:
        is_admin_hr = _is_admin_or_hr(current_user)

        if is_admin_hr:
            return self.request_repo.list_requests(
                db, employee_id=employee_id, status=status_filter, skip=skip, limit=limit
            )

        caller_emp = _get_caller_employee(db, current_user)
        roles = _get_user_roles(current_user)

        if ROLE_MANAGER in roles:
            subordinates = self.emp_repo.get_all_subordinate_ids(db, caller_emp.id)
            allowed_ids = subordinates | {caller_emp.id}
            if employee_id is not None:
                if employee_id not in allowed_ids:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Managers can only view requests of themselves or their subordinates",
                    )
                return self.request_repo.list_requests(
                    db, employee_id=employee_id, status=status_filter, skip=skip, limit=limit
                )
            return self.request_repo.list_requests(
                db, allowed_employee_ids=allowed_ids, status=status_filter, skip=skip, limit=limit
            )

        # Standard Employee: strictly self
        if employee_id is not None and employee_id != caller_emp.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Employees can only view their own leave requests",
            )
        return self.request_repo.list_requests(
            db, employee_id=caller_emp.id, status=status_filter, skip=skip, limit=limit
        )


# ============================================================================
# 2. ATTENDANCE MANAGEMENT SERVICE
# ============================================================================

class AttendanceService:
    def __init__(self):
        self.repo = attendance_repository
        self.emp_repo = employee_repository

    def check_in(self, db: Session, notes: Optional[str], current_user: User) -> AttendanceRecord:
        emp = _get_caller_employee(db, current_user)
        settings = get_settings()
        try:
            tz = ZoneInfo(settings.COMPANY_TIMEZONE)
        except Exception:
            tz = timezone.utc
        local_now = datetime.now(tz)
        today = local_now.date()

        existing = self.repo.get_by_date(db, emp.id, today)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Attendance check-in already recorded for today",
            )

        now_utc = datetime.now(timezone.utc)
        # Determine late arrival: standard workday starts at 09:30 local company time
        is_late = (local_now.hour > 9 or (local_now.hour == 9 and local_now.minute > 30))

        record = AttendanceRecord(
            employee_id=emp.id,
            date=today,
            check_in=now_utc,
            check_out=None,
            work_hours=None,
            status="PRESENT",
            is_late=is_late,
            is_early_departure=False,
            notes=notes,
        )
        db.add(record)
        db.flush()
        hr_audit_log_repository.log(
            db,
            entity_type="ATTENDANCE",
            entity_id=record.id,
            action="CHECK_IN",
            actor_user_id=current_user.id,
            details=f"Check-in recorded for date {today} at {now_utc.isoformat()} (local {local_now.strftime('%H:%M:%S')})",
        )
        db.commit()
        db.refresh(record)
        return record

    def check_out(self, db: Session, notes: Optional[str], current_user: User) -> AttendanceRecord:
        emp = _get_caller_employee(db, current_user)
        settings = get_settings()
        try:
            tz = ZoneInfo(settings.COMPANY_TIMEZONE)
        except Exception:
            tz = timezone.utc
        local_now = datetime.now(tz)
        today = local_now.date()

        record = self.repo.get_by_date(db, emp.id, today)
        if not record or not record.check_in:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot check-out without prior check-in for today",
            )
        if record.check_out:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Already checked out for today",
            )

        now_utc = datetime.now(timezone.utc)
        check_in_time = record.check_in
        if check_in_time.tzinfo is None:
            check_in_time = check_in_time.replace(tzinfo=timezone.utc)

        if now_utc < check_in_time:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Check-out time cannot be earlier than check-in time",
            )

        record.check_out = now_utc

        # Calculate work hours in decimal
        seconds_worked = (now_utc - check_in_time).total_seconds()
        hours_worked = max(0.0, round(seconds_worked / 3600.0, 2))
        record.work_hours = hours_worked

        if hours_worked < 4.0:
            record.status = "HALF_DAY"

        # Early departure if leaving before 17:00 local company time
        if local_now.hour < 17:
            record.is_early_departure = True

        if notes:
            record.notes = (record.notes + " | " + notes) if record.notes else notes

        hr_audit_log_repository.log(
            db,
            entity_type="ATTENDANCE",
            entity_id=record.id,
            action="CHECK_OUT",
            actor_user_id=current_user.id,
            details=f"Check-out recorded for date {today} at {now_utc.isoformat()} (hours worked: {hours_worked})",
        )
        db.commit()
        db.refresh(record)
        return record

    def list_attendance(
        self,
        db: Session,
        employee_id: Optional[int],
        start_date: Optional[date],
        end_date: Optional[date],
        status_filter: Optional[str],
        current_user: User,
        skip: int = 0,
        limit: int = 100,
    ) -> List[AttendanceRecord]:
        if _is_admin_or_hr(current_user):
            return self.repo.list_records(
                db,
                employee_id=employee_id,
                start_date=start_date,
                end_date=end_date,
                status=status_filter,
                skip=skip,
                limit=limit,
            )

        caller_emp = _get_caller_employee(db, current_user)
        roles = _get_user_roles(current_user)

        if ROLE_MANAGER in roles:
            subordinates = self.emp_repo.get_all_subordinate_ids(db, caller_emp.id)
            allowed_ids = subordinates | {caller_emp.id}
            if employee_id is not None:
                if employee_id not in allowed_ids:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Managers can only view attendance of their reporting subordinates",
                    )
                return self.repo.list_records(
                    db,
                    employee_id=employee_id,
                    start_date=start_date,
                    end_date=end_date,
                    status=status_filter,
                    skip=skip,
                    limit=limit,
                )
            return self.repo.list_records(
                db,
                allowed_employee_ids=allowed_ids,
                start_date=start_date,
                end_date=end_date,
                status=status_filter,
                skip=skip,
                limit=limit,
            )

        # Standard Employee
        if employee_id is not None and employee_id != caller_emp.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Employees can only view their own attendance",
            )
        return self.repo.list_records(
            db,
            employee_id=caller_emp.id,
            start_date=start_date,
            end_date=end_date,
            status=status_filter,
            skip=skip,
            limit=limit,
        )


# ============================================================================
# 3. COMPANY HOLIDAY MANAGEMENT SERVICE
# ============================================================================

class HolidayService:
    def __init__(self):
        self.repo = holiday_repository

    def create_holiday(self, db: Session, data: CompanyHolidayCreate, current_user: User) -> CompanyHoliday:
        if not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR Admin or Super Admin can create company holidays",
            )
        existing = self.repo.get_by_date_and_dept(db, data.date, data.department_id)
        if existing:
            dept_label = f"department {data.department_id}" if data.department_id else "entire company"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A holiday already exists on {data.date} for {dept_label}",
            )
        holiday = CompanyHoliday(
            name=data.name,
            date=data.date,
            year=data.date.year,
            description=data.description,
            department_id=data.department_id,
            is_active=data.is_active,
        )
        db.add(holiday)
        db.commit()
        db.refresh(holiday)
        return holiday

    def update_holiday(
        self, db: Session, holiday_id: int, data: CompanyHolidayUpdate, current_user: User
    ) -> CompanyHoliday:
        if not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR Admin or Super Admin can update company holidays",
            )
        holiday = self.repo.get(db, holiday_id)
        if not holiday:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company holiday not found")

        update_dict = data.model_dump(exclude_unset=True)
        target_date = update_dict.get("date", holiday.date)
        target_dept = update_dict.get("department_id", holiday.department_id)

        if target_date != holiday.date or target_dept != holiday.department_id:
            existing = self.repo.get_by_date_and_dept(db, target_date, target_dept)
            if existing and existing.id != holiday.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"A holiday already exists on {target_date} for this scope",
                )
            update_dict["year"] = target_date.year

        return self.repo.update(db, db_obj=holiday, obj_in=update_dict)

    def delete_holiday(self, db: Session, holiday_id: int, current_user: User) -> None:
        if not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR Admin or Super Admin can delete company holidays",
            )
        holiday = self.repo.get(db, holiday_id)
        if not holiday:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company holiday not found")
        self.repo.remove(db, id=holiday_id)

    def list_holidays(
        self,
        db: Session,
        year: Optional[int],
        department_id: Optional[int],
        is_active: Optional[bool] = True,
        skip: int = 0,
        limit: int = 100,
    ) -> List[CompanyHoliday]:
        return self.repo.list_holidays(
            db, year=year, department_id=department_id, is_active=is_active, skip=skip, limit=limit
        )


# ============================================================================
# 4. RESIGNATION MANAGEMENT SERVICE
# ============================================================================

class ResignationService:
    def __init__(self):
        self.repo = resignation_repository
        self.emp_repo = employee_repository

    def submit_resignation(
        self, db: Session, data: ResignationSubmitRequest, current_user: User
    ) -> ResignationRequest:
        emp = _get_caller_employee(db, current_user)

        today = datetime.now(timezone.utc).date()
        if data.proposed_last_working_day < today:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Proposed last working day cannot be in the past",
            )

        existing = self.repo.get_by_employee_id(db, emp.id)
        if existing:
            if existing.status in ["SUBMITTED", "UNDER_REVIEW", "APPROVED"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"An active resignation request (#{existing.id}) is already {existing.status}",
                )
            # Re-submission after terminal status (WITHDRAWN or REJECTED)
            # Preserve prior action history in audit log
            hr_audit_log_repository.log(
                db,
                entity_type="RESIGNATION_REQUEST",
                entity_id=existing.id,
                action="ARCHIVED_PRIOR_STATE",
                actor_user_id=current_user.id,
                details=f"Prior resignation was {existing.status}. Re-submitting new resignation request.",
            )
            existing.resignation_date = today
            existing.proposed_last_working_day = data.proposed_last_working_day
            existing.confirmed_last_working_day = None
            existing.reason = data.reason
            existing.status = "SUBMITTED"
            existing.manager_feedback = None
            existing.hr_feedback = None
            existing.exit_interview_completed = False
            existing.company_assets_returned = False
            existing.action_by_user_id = None
            existing.action_at = None
            db.flush()
            hr_audit_log_repository.log(
                db,
                entity_type="RESIGNATION_REQUEST",
                entity_id=existing.id,
                action="SUBMITTED",
                actor_user_id=current_user.id,
                details=f"Re-submitted resignation with proposed LWD {data.proposed_last_working_day}",
            )
            db.commit()
            db.refresh(existing)
            return existing

        resignation = ResignationRequest(
            employee_id=emp.id,
            resignation_date=today,
            proposed_last_working_day=data.proposed_last_working_day,
            reason=data.reason,
            status="SUBMITTED",
        )
        db.add(resignation)
        db.flush()
        hr_audit_log_repository.log(
            db,
            entity_type="RESIGNATION_REQUEST",
            entity_id=resignation.id,
            action="SUBMITTED",
            actor_user_id=current_user.id,
            details=f"Submitted resignation with proposed LWD {data.proposed_last_working_day}",
        )
        db.commit()
        db.refresh(resignation)
        # Notify HR Admins
        try:
            hr_users = db.query(User).filter(User.is_active == True, User.roles.any(Role.name.in_([ROLE_HR_ADMIN, ROLE_SUPER_ADMIN]))).all()
            for hr_u in hr_users:
                notification_service.create_notification(
                    db=db,
                    user_id=hr_u.id,
                    title="New Resignation Submitted",
                    message=f"{emp.full_name} ({emp.employee_code}) submitted a resignation request with proposed last working day {data.proposed_last_working_day}.",
                    category="RESIGNATION",
                    priority="HIGH",
                    reference_type="RESIGNATION_REQUEST",
                    reference_id=resignation.id,
                )
        except Exception:
            pass
        return resignation

    def review_resignation(
        self,
        db: Session,
        resignation_id: int,
        review: ResignationReviewRequest,
        current_user: User,
    ) -> ResignationRequest:
        res = self.repo.get(db, resignation_id)
        if not res:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resignation request not found")

        target_status = review.status.strip().upper()
        allowed_statuses = ["UNDER_REVIEW", "APPROVED", "REJECTED", "WITHDRAWN", "COMPLETED"]
        if target_status not in allowed_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Status must be one of {allowed_statuses}",
            )

        # Enforce strict state machine transitions
        valid_transitions = {
            "SUBMITTED": ["UNDER_REVIEW", "APPROVED", "REJECTED", "WITHDRAWN"],
            "UNDER_REVIEW": ["APPROVED", "REJECTED", "WITHDRAWN"],
            "APPROVED": ["COMPLETED", "REJECTED"],
            "REJECTED": [],
            "WITHDRAWN": [],
            "COMPLETED": [],
        }
        if target_status not in valid_transitions.get(res.status, []):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid resignation status transition: cannot transition from {res.status} to {target_status}",
            )

        emp = self.emp_repo.get(db, res.employee_id)
        is_self = (emp.user_id == current_user.id)
        is_admin_hr = _is_admin_or_hr(current_user)

        # 1. Withdrawal by applicant
        if target_status == "WITHDRAWN":
            if not is_self and not is_admin_hr:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only the resigning employee or HR Admin can withdraw this resignation",
                )
            if res.status not in ["SUBMITTED", "UNDER_REVIEW"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot withdraw a resignation that is already {res.status}",
                )
            res.status = "WITHDRAWN"
            res.action_by_user_id = current_user.id
            res.action_at = datetime.now(timezone.utc)
            hr_audit_log_repository.log(
                db,
                entity_type="RESIGNATION_REQUEST",
                entity_id=res.id,
                action="WITHDRAWN",
                actor_user_id=current_user.id,
                details=f"Resignation #{res.id} withdrawn by applicant",
            )
            db.commit()
            db.refresh(res)
            return res

        # 2. Manager Review (Can set to UNDER_REVIEW and provide feedback)
        if not is_admin_hr:
            caller_emp = employee_repository.get_by_user_id(db, current_user.id)
            if not caller_emp:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
            subordinates = self.emp_repo.get_all_subordinate_ids(db, caller_emp.id)
            if res.employee_id not in subordinates:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Managers can only review resignations of their direct reporting subordinates",
                )
            if target_status not in ["UNDER_REVIEW"]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Managers can only submit feedback and move status to UNDER_REVIEW. Final approval/rejection requires HR Admin.",
                )
            if review.manager_feedback:
                res.manager_feedback = review.manager_feedback
            res.status = "UNDER_REVIEW"
            hr_audit_log_repository.log(
                db,
                entity_type="RESIGNATION_REQUEST",
                entity_id=res.id,
                action="UNDER_REVIEW",
                actor_user_id=current_user.id,
                details=f"Manager review: {review.manager_feedback or 'None'}",
            )
            db.commit()
            db.refresh(res)
            return res

        # 3. HR Admin Review (Full authority: APPROVAL, REJECTION, COMPLETED, LWD confirmation)
        if review.manager_feedback:
            res.manager_feedback = review.manager_feedback
        if review.hr_feedback:
            res.hr_feedback = review.hr_feedback
        if review.confirmed_last_working_day:
            res.confirmed_last_working_day = review.confirmed_last_working_day
        if review.exit_interview_completed is not None:
            res.exit_interview_completed = review.exit_interview_completed
        if review.company_assets_returned is not None:
            res.company_assets_returned = review.company_assets_returned

        # Validate offboarding checklist before allowing final completion
        if target_status == "COMPLETED":
            if not res.exit_interview_completed or not res.company_assets_returned:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot finalize resignation completion: Both exit interview and company assets return must be completed",
                )

        res.status = target_status
        res.action_by_user_id = current_user.id
        res.action_at = datetime.now(timezone.utc)

        # When completed, mark employee status as RESIGNED without deleting records
        if target_status == "COMPLETED" and emp:
            emp.employment_status = "RESIGNED"

        hr_audit_log_repository.log(
            db,
            entity_type="RESIGNATION_REQUEST",
            entity_id=res.id,
            action=target_status,
            actor_user_id=current_user.id,
            details=f"Status set to {target_status}. Confirmed LWD: {res.confirmed_last_working_day}, Assets returned: {res.company_assets_returned}",
        )
        db.commit()
        db.refresh(res)
        # Notify employee if actioned by manager or HR
        if not is_self and emp and emp.user_id:
            try:
                notification_service.create_notification(
                    db=db,
                    user_id=emp.user_id,
                    title=f"Resignation Request {target_status}",
                    message=f"Your resignation request status has been updated to {target_status}.",
                    category="RESIGNATION",
                    priority="HIGH",
                    reference_type="RESIGNATION_REQUEST",
                    reference_id=res.id,
                )
            except Exception:
                pass
        return res

    def get_resignation(self, db: Session, employee_id: int, current_user: User) -> ResignationRequest:
        emp = self.emp_repo.get(db, employee_id)
        if not emp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

        is_self = (emp.user_id == current_user.id)
        if not is_self and not _is_admin_or_hr(current_user):
            caller_emp = employee_repository.get_by_user_id(db, current_user.id)
            if not caller_emp:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
            subordinates = self.emp_repo.get_all_subordinate_ids(db, caller_emp.id)
            if employee_id not in subordinates:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

        res = self.repo.get_by_employee_id(db, employee_id)
        if not res:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No resignation record found")
        return res

    def list_resignations(
        self,
        db: Session,
        status_filter: Optional[str],
        current_user: User,
        skip: int = 0,
        limit: int = 100,
    ) -> List[ResignationRequest]:
        if _is_admin_or_hr(current_user):
            return self.repo.list_requests(db, status=status_filter, skip=skip, limit=limit)

        caller_emp = _get_caller_employee(db, current_user)
        roles = _get_user_roles(current_user)

        if ROLE_MANAGER in roles:
            subordinates = self.emp_repo.get_all_subordinate_ids(db, caller_emp.id)
            return self.repo.list_requests(
                db, allowed_employee_ids=subordinates, status=status_filter, skip=skip, limit=limit
            )

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Employees cannot view the resignation list",
        )


# ============================================================================
# 5. HR POLICY MANAGEMENT SERVICE
# ============================================================================

class PolicyService:
    def __init__(self):
        self.repo = policy_repository

    def create_policy(self, db: Session, data: HRPolicyCreate, current_user: User) -> HRPolicy:
        if not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR Admin or Super Admin can create HR policies",
            )
        existing = self.repo.get_by_code(db, data.code)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"HR Policy with code '{data.code}' already exists",
            )
        policy = self.repo.create(db, obj_in=data)
        hr_audit_log_repository.log(
            db,
            entity_type="HR_POLICY",
            entity_id=policy.id,
            action="CREATED",
            actor_user_id=current_user.id,
            details=f"Policy {policy.code} v{policy.version} created",
        )
        return policy

    def update_policy(
        self, db: Session, policy_id: int, data: HRPolicyUpdate, current_user: User
    ) -> HRPolicy:
        if not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR Admin or Super Admin can update HR policies",
            )
        policy = self.repo.get(db, policy_id)
        if not policy:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="HR Policy not found")

        # Preserve previous version history snapshot before modifying
        snapshot = {
            "version": policy.version,
            "title": policy.title,
            "category": policy.category,
            "content": policy.content,
            "effective_date": str(policy.effective_date),
            "is_active": policy.is_active,
        }
        hr_audit_log_repository.log(
            db,
            entity_type="HR_POLICY",
            entity_id=policy.id,
            action="VERSION_ARCHIVED",
            actor_user_id=current_user.id,
            details=json.dumps(snapshot),
        )

        update_dict = data.model_dump(exclude_unset=True)
        updated = self.repo.update(db, db_obj=policy, obj_in=update_dict)
        hr_audit_log_repository.log(
            db,
            entity_type="HR_POLICY",
            entity_id=updated.id,
            action="UPDATED",
            actor_user_id=current_user.id,
            details=f"Policy updated to v{updated.version}",
        )
        return updated

    def get_policy(self, db: Session, policy_id: int, current_user: User) -> HRPolicy:
        policy = self.repo.get(db, policy_id)
        if not policy:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="HR Policy not found")
        today = datetime.now(timezone.utc).date()
        if not _is_admin_or_hr(current_user):
            if not policy.is_active or policy.effective_date > today:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="HR Policy not found")
        return policy

    def list_policies(
        self,
        db: Session,
        category: Optional[str],
        is_active: Optional[bool],
        current_user: User,
        skip: int = 0,
        limit: int = 100,
    ) -> List[HRPolicy]:
        effective_before = None
        if not _is_admin_or_hr(current_user):
            # Normal users only see active and currently effective policies
            is_active = True
            effective_before = datetime.now(timezone.utc).date()
        return self.repo.list_policies(
            db,
            category=category,
            is_active=is_active,
            effective_before=effective_before,
            skip=skip,
            limit=limit,
        )


leave_service = LeaveService()
attendance_service = AttendanceService()
holiday_service = HolidayService()
resignation_service = ResignationService()
policy_service = PolicyService()
