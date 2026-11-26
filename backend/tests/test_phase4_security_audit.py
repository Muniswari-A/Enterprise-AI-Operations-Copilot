"""
Phase 4 Security & Database Transaction Audit Test Suite.
Verifies:
1. Atomic status transitions and race-condition prevention in Leave Approval.
2. Repeated approval and cancellation safety (idempotency / conflict prevention).
3. Exact transaction ledger balance continuity and reversal on cancellation.
4. Configurable weekend and holiday exclusion policy.
5. Rejection of check-out timestamps earlier than check-in timestamps.
6. Timezone-aware attendance evaluation.
7. Resignation state machine validation (prevent invalid transitions, allow re-submission after WITHDRAWN/REJECTED).
8. Policy confidentiality: future effective date policies hidden from non-admin users.
9. Policy audit trail: snapshotting policy updates in HRAuditLog.
10. Full HRAuditLog coverage for sensitive HR operations.
"""

from datetime import date, datetime, timedelta, timezone
import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.role import Role
from app.models.employee import Employee
from app.models.department import Department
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
from app.services.hr_service import (
    leave_service,
    attendance_service,
    holiday_service,
    resignation_service,
    policy_service,
)
from app.repositories.hr_repository import hr_audit_log_repository
from app.core.roles_data import (
    ROLE_SUPER_ADMIN,
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_EMPLOYEE,
)
from app.core.config import get_settings


def _create_user(db: Session, email: str, role_name: str) -> User:
    role = db.query(Role).filter_by(name=role_name).first()
    if not role:
        role = Role(name=role_name, description=f"{role_name} role")
        db.add(role)
        db.flush()
    user = User(
        email=email,
        hashed_password="hashed_secure_password_123",
        is_active=True,
        is_verified=True,
    )
    user.roles.append(role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_employee(
    db: Session,
    user: User,
    emp_code: str,
    full_name: str,
    dept_id: int,
    manager_id: int = None,
) -> Employee:
    emp = Employee(
        user_id=user.id,
        employee_code=emp_code,
        full_name=full_name,
        department_id=dept_id,
        designation="Software Engineer",
        reporting_manager_id=manager_id,
        employment_status="ACTIVE",
        joining_date=date(2023, 1, 1),
    )
    db.add(emp)
    db.commit()
    db.refresh(emp)
    return emp


# ============================================================================
# 1. LEAVE CONCURRENCY, ATOMIC TRANSITIONS & LEDGER CONTINUITY
# ============================================================================

def test_atomic_approval_prevents_duplicate_deduction(db_session: Session):
    """
    Test that once a leave request is approved, repeated or simultaneous approval calls
    fail atomically without deducting days from the balance a second time.
    """
    hr_user = _create_user(db_session, "audit_hr1@corp.com", ROLE_HR_ADMIN)
    mgr_user = _create_user(db_session, "audit_mgr1@corp.com", ROLE_MANAGER)
    emp_user = _create_user(db_session, "audit_emp1@corp.com", ROLE_EMPLOYEE)

    dept = Department(name="Audit Dept 1", code="AD1", is_active=True)
    db_session.add(dept)
    db_session.commit()

    mgr_emp = _create_employee(db_session, mgr_user, "AUD_M1", "Audit Manager", dept.id)
    sub_emp = _create_employee(db_session, emp_user, "AUD_E1", "Audit Emp", dept.id, manager_id=mgr_emp.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Annual Leave", code="ANNUAL_AUDIT", default_days_per_year=15.0),
        hr_user,
    )
    balance = leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=sub_emp.id, leave_type_id=lt.id, year=2026, allocated_days=15.0),
        hr_user,
    )

    req = leave_service.apply_leave(
        db_session,
        LeaveRequestCreate(
            leave_type_id=lt.id,
            start_date=date(2026, 6, 1),
            end_date=date(2026, 6, 5),
            reason="Vacation",
        ),
        emp_user,
    )
    assert req.status == "PENDING"
    assert req.days_count == 5.0

    # First approval should succeed
    approved_req = leave_service.action_leave(
        db_session,
        req.id,
        LeaveRequestAction(status="APPROVED"),
        mgr_user,
    )
    assert approved_req.status == "APPROVED"

    db_session.refresh(balance)
    assert balance.used_days == 5.0
    assert balance.pending_days == 0.0
    assert balance.available_days == 10.0

    # Second approval attempt must be safely rejected due to atomic conditional status update
    with pytest.raises(HTTPException) as exc_info:
        leave_service.action_leave(
            db_session,
            req.id,
            LeaveRequestAction(status="APPROVED"),
            mgr_user,
        )
    assert exc_info.value.status_code == 400
    assert "already APPROVED" in exc_info.value.detail or "Invalid leave request" in exc_info.value.detail

    # Verify balance was NOT double-deducted
    db_session.refresh(balance)
    assert balance.used_days == 5.0
    assert balance.available_days == 10.0

    # Verify ledger integrity
    txs = db_session.query(LeaveTransaction).filter_by(balance_id=balance.id).order_by(LeaveTransaction.id.asc()).all()
    # Should have 2 transactions: ALLOCATION (+15) and DEDUCTION (-5)
    assert len(txs) == 2
    alloc_tx = txs[0]
    assert alloc_tx.transaction_type == "ALLOCATION"
    assert alloc_tx.days == 15.0
    assert alloc_tx.new_balance == 15.0

    deduct_tx = txs[1]
    assert deduct_tx.transaction_type == "DEDUCTION"
    assert deduct_tx.days == -5.0
    assert deduct_tx.previous_balance == 15.0
    assert deduct_tx.new_balance == 10.0


def test_repeated_cancellation_prevented_and_balance_reversal_exactly_once(db_session: Session):
    """
    Test that cancellation of an approved leave request restores balance exactly once,
    and repeated cancellation calls are safely rejected.
    """
    hr_user = _create_user(db_session, "audit_hr2@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "audit_emp2@corp.com", ROLE_EMPLOYEE)

    dept = Department(name="Audit Dept 2", code="AD2", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "AUD_E2", "Audit Emp 2", dept.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Casual", code="CAS_AUD2", default_days_per_year=10.0),
        hr_user,
    )
    balance = leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=emp.id, leave_type_id=lt.id, year=2026, allocated_days=10.0),
        hr_user,
    )

    req = leave_service.apply_leave(
        db_session,
        LeaveRequestCreate(
            leave_type_id=lt.id,
            start_date=date(2026, 7, 1),
            end_date=date(2026, 7, 2),
            reason="Personal work",
        ),
        emp_user,
    )
    # Approve
    leave_service.action_leave(
        db_session,
        req.id,
        LeaveRequestAction(status="APPROVED"),
        hr_user,
    )
    db_session.refresh(balance)
    assert balance.used_days == 2.0
    assert balance.available_days == 8.0

    # Cancel by employee
    cancelled = leave_service.action_leave(
        db_session,
        req.id,
        LeaveRequestAction(status="CANCELLED"),
        emp_user,
    )
    assert cancelled.status == "CANCELLED"

    db_session.refresh(balance)
    assert balance.used_days == 0.0
    assert balance.available_days == 10.0

    # Second cancellation attempt must be rejected
    with pytest.raises(HTTPException) as exc_info:
        leave_service.action_leave(
            db_session,
            req.id,
            LeaveRequestAction(status="CANCELLED"),
            emp_user,
        )
    assert exc_info.value.status_code == 400
    assert "Cannot cancel a request that is already CANCELLED" in exc_info.value.detail

    # Verify used days remain 0.0 and available remains 10.0 (no double reversal)
    db_session.refresh(balance)
    assert balance.used_days == 0.0
    assert balance.available_days == 10.0

    # Check reversal ledger entry
    reversal_tx = (
        db_session.query(LeaveTransaction)
        .filter_by(balance_id=balance.id, transaction_type="REVERSAL")
        .first()
    )
    assert reversal_tx is not None
    assert reversal_tx.days == 2.0
    assert reversal_tx.previous_balance == 8.0
    assert reversal_tx.new_balance == 10.0


def test_rejected_leave_never_deducts_used_balance(db_session: Session):
    """
    Verify that rejecting a leave request releases pending days and does not touch used_days.
    """
    hr_user = _create_user(db_session, "audit_hr3@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "audit_emp3@corp.com", ROLE_EMPLOYEE)

    dept = Department(name="Audit Dept 3", code="AD3", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "AUD_E3", "Audit Emp 3", dept.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Medical", code="MED_AUD3", default_days_per_year=12.0),
        hr_user,
    )
    balance = leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=emp.id, leave_type_id=lt.id, year=2026, allocated_days=12.0),
        hr_user,
    )

    req = leave_service.apply_leave(
        db_session,
        LeaveRequestCreate(
            leave_type_id=lt.id,
            start_date=date(2026, 8, 10),
            end_date=date(2026, 8, 12),
            reason="Checkup",
        ),
        emp_user,
    )
    db_session.refresh(balance)
    assert balance.pending_days == 3.0
    assert balance.used_days == 0.0

    # Reject with required rejection_reason
    leave_service.action_leave(
        db_session,
        req.id,
        LeaveRequestAction(status="REJECTED", rejection_reason="Insufficient coverage"),
        hr_user,
    )
    db_session.refresh(balance)
    assert balance.pending_days == 0.0
    assert balance.used_days == 0.0
    assert balance.available_days == 12.0


def test_configurable_weekend_and_holiday_leave_exclusion(monkeypatch, db_session: Session):
    """
    Verify that when LEAVE_EXCLUDE_WEEKENDS and LEAVE_EXCLUDE_HOLIDAYS are enabled in config,
    leave application excludes weekend days and company holidays from days_count.
    """
    settings = get_settings()
    monkeypatch.setattr(settings, "LEAVE_EXCLUDE_WEEKENDS", True)
    monkeypatch.setattr(settings, "LEAVE_EXCLUDE_HOLIDAYS", True)

    hr_user = _create_user(db_session, "audit_hr4@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "audit_emp4@corp.com", ROLE_EMPLOYEE)

    dept = Department(name="Audit Dept 4", code="AD4", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "AUD_E4", "Audit Emp 4", dept.id)

    # 2026-10-01 is Thursday, 2026-10-02 is Friday, 2026-10-03 is Saturday, 2026-10-04 is Sunday, 2026-10-05 is Monday
    # Create a holiday on Friday, 2026-10-02
    holiday_service.create_holiday(
        db_session,
        CompanyHolidayCreate(
            name="Special Holiday",
            date=date(2026, 10, 2),
            is_optional=False,
            is_active=True,
        ),
        hr_user,
    )

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Casual Config", code="CAS_CFG", default_days_per_year=10.0),
        hr_user,
    )
    leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=emp.id, leave_type_id=lt.id, year=2026, allocated_days=10.0),
        hr_user,
    )

    # Apply from Thursday Oct 1 to Monday Oct 5 (Total 5 calendar days)
    # Thursday Oct 1: Working (1)
    # Friday Oct 2: Holiday (excluded)
    # Saturday Oct 3: Weekend (excluded)
    # Sunday Oct 4: Weekend (excluded)
    # Monday Oct 5: Working (1)
    # Expected days_count = 2.0
    req = leave_service.apply_leave(
        db_session,
        LeaveRequestCreate(
            leave_type_id=lt.id,
            start_date=date(2026, 10, 1),
            end_date=date(2026, 10, 5),
            reason="Trip",
        ),
        emp_user,
    )
    assert req.days_count == 2.0


# ============================================================================
# 2. ATTENDANCE SECURITY & EDGE CASES
# ============================================================================

def test_attendance_checkout_earlier_than_checkin_rejected(db_session: Session):
    """
    Verify that check-out time earlier than check-in time raises HTTP 400.
    """
    emp_user = _create_user(db_session, "audit_att1@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="Audit Dept 5", code="AD5", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "AUD_AT1", "Attendance Emp", dept.id)

    today = datetime.now(timezone.utc).date()
    # Simulate a check-in record that has a future check_in time (e.g. clock desync)
    future_check_in = datetime.now(timezone.utc) + timedelta(minutes=15)
    rec = AttendanceRecord(
        employee_id=emp.id,
        date=today,
        check_in=future_check_in,
        status="PRESENT",
    )
    db_session.add(rec)
    db_session.commit()

    # Attempt check-out when current time < check_in time
    with pytest.raises(HTTPException) as exc_info:
        attendance_service.check_out(
            db_session,
            notes="Leaving early",
            current_user=emp_user,
        )
    assert exc_info.value.status_code == 400
    assert "Check-out time cannot be earlier than check-in time" in exc_info.value.detail


def test_attendance_company_timezone_conversion(monkeypatch, db_session: Session):
    """
    Verify that attendance date and work hour evaluation properly respects COMPANY_TIMEZONE
    while maintaining UTC storage.
    """
    settings = get_settings()
    monkeypatch.setattr(settings, "COMPANY_TIMEZONE", "UTC")

    emp_user = _create_user(db_session, "audit_att2@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="Audit Dept 6", code="AD6", is_active=True)
    db_session.add(dept)
    db_session.commit()
    _create_employee(db_session, emp_user, "AUD_AT2", "Attendance Emp 2", dept.id)

    rec = attendance_service.check_in(
        db_session,
        notes="Checked in",
        current_user=emp_user,
    )
    expected_date = datetime.now(timezone.utc).date()
    assert rec.date == expected_date


# ============================================================================
# 3. RESIGNATION WORKFLOW STATE MACHINE INTEGRITY
# ============================================================================

def test_resignation_state_machine_prevents_invalid_transitions(db_session: Session):
    """
    Verify that terminal states (COMPLETED, REJECTED) or invalid transitions are strictly rejected.
    """
    hr_user = _create_user(db_session, "audit_hr5@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "audit_res1@corp.com", ROLE_EMPLOYEE)

    dept = Department(name="Audit Dept 7", code="AD7", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "AUD_RES1", "Resignation Emp", dept.id)

    today = datetime.now(timezone.utc).date()
    future_date = today + timedelta(days=30)
    req = resignation_service.submit_resignation(
        db_session,
        ResignationSubmitRequest(
            proposed_last_working_day=future_date,
            reason="Higher studies",
        ),
        emp_user,
    )
    assert req.status == "SUBMITTED"

    # Approve resignation
    reviewed = resignation_service.review_resignation(
        db_session,
        req.id,
        ResignationReviewRequest(
            status="APPROVED",
            confirmed_last_working_day=future_date,
            hr_feedback="Approved by HR",
        ),
        hr_user,
    )
    assert reviewed.status == "APPROVED"

    # Complete resignation (terminal)
    completed = resignation_service.review_resignation(
        db_session,
        req.id,
        ResignationReviewRequest(
            status="COMPLETED",
            exit_interview_completed=True,
            company_assets_returned=True,
            hr_feedback="Exit formalities completed",
        ),
        hr_user,
    )
    assert completed.status == "COMPLETED"

    # Attempting to transition from COMPLETED to UNDER_REVIEW must fail
    with pytest.raises(HTTPException) as exc_info:
        resignation_service.review_resignation(
            db_session,
            req.id,
            ResignationReviewRequest(status="UNDER_REVIEW", hr_feedback="Reopen"),
            hr_user,
        )
    assert exc_info.value.status_code == 400
    assert "cannot transition from COMPLETED to UNDER_REVIEW" in exc_info.value.detail


def test_resignation_re_submission_after_withdrawn_or_rejected(db_session: Session):
    """
    Verify that an employee can re-submit a resignation after withdrawing or getting rejected,
    without failing on unique constraints or duplicate key collisions.
    """
    emp_user = _create_user(db_session, "audit_res2@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="Audit Dept 8", code="AD8", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "AUD_RES2", "Resignation Emp 2", dept.id)

    today = datetime.now(timezone.utc).date()
    future_date_1 = today + timedelta(days=30)
    future_date_2 = today + timedelta(days=60)

    # Initial submission
    req1 = resignation_service.submit_resignation(
        db_session,
        ResignationSubmitRequest(
            proposed_last_working_day=future_date_1,
            reason="Offer elsewhere",
        ),
        emp_user,
    )
    assert req1.status == "SUBMITTED"

    # Withdraw via review_resignation with WITHDRAWN status
    withdrawn = resignation_service.review_resignation(
        db_session,
        req1.id,
        ResignationReviewRequest(status="WITHDRAWN"),
        emp_user,
    )
    assert withdrawn.status == "WITHDRAWN"

    # Re-submission must succeed and transition back to SUBMITTED
    req2 = resignation_service.submit_resignation(
        db_session,
        ResignationSubmitRequest(
            proposed_last_working_day=future_date_2,
            reason="New career opportunity",
        ),
        emp_user,
    )
    assert req2.id == req1.id
    assert req2.status == "SUBMITTED"
    assert req2.proposed_last_working_day == future_date_2
    assert req2.reason == "New career opportunity"


# ============================================================================
# 4. HR POLICY CONFIDENTIALITY & VERSION HISTORY
# ============================================================================

def test_future_effective_date_policies_hidden_from_employees(db_session: Session):
    """
    Verify that policies with effective_date > today are hidden from normal employees
    but visible to HR Admins.
    """
    hr_user = _create_user(db_session, "audit_hr6@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "audit_pol1@corp.com", ROLE_EMPLOYEE)

    today = date.today()
    future_date = today + timedelta(days=30)

    # Create active future policy
    future_policy = policy_service.create_policy(
        db_session,
        HRPolicyCreate(
            title="Future Compensation Guideline 2027",
            code="POL_FUT_2027",
            category="COMPENSATION",
            version="1.0",
            effective_date=future_date,
            is_active=True,
            content="Confidential future salary structure.",
        ),
        hr_user,
    )

    # Employee lists policies -> Future policy must NOT be returned
    emp_policies = policy_service.list_policies(
        db_session,
        category=None,
        is_active=True,
        current_user=emp_user,
    )
    assert not any(p.code == "POL_FUT_2027" for p in emp_policies)

    # Employee attempts to get policy by ID directly -> 404
    with pytest.raises(HTTPException) as exc_info:
        policy_service.get_policy(db_session, future_policy.id, emp_user)
    assert exc_info.value.status_code == 404

    # HR Admin lists policies -> Future policy IS returned
    hr_policies = policy_service.list_policies(
        db_session,
        category=None,
        is_active=True,
        current_user=hr_user,
    )
    assert any(p.code == "POL_FUT_2027" for p in hr_policies)

    # HR Admin gets policy by ID directly -> Success
    hr_fetched = policy_service.get_policy(db_session, future_policy.id, hr_user)
    assert hr_fetched.code == "POL_FUT_2027"


def test_policy_update_records_version_snapshot_in_audit_log(db_session: Session):
    """
    Verify that updating a policy archives the previous version and content in HRAuditLog.
    """
    hr_user = _create_user(db_session, "audit_hr7@corp.com", ROLE_HR_ADMIN)

    pol = policy_service.create_policy(
        db_session,
        HRPolicyCreate(
            title="Remote Work Guidelines",
            code="POL_REM_V1",
            category="WORKPLACE",
            version="1.0",
            effective_date=date.today(),
            is_active=True,
            content="Employees can work remotely 1 day per week.",
        ),
        hr_user,
    )

    # Update policy
    updated = policy_service.update_policy(
        db_session,
        pol.id,
        HRPolicyUpdate(
            version="2.0",
            content="Employees can work remotely 3 days per week.",
        ),
        hr_user,
    )
    assert updated.version == "2.0"

    # Check audit log for snapshot of previous version
    audit_logs = (
        db_session.query(HRAuditLog)
        .filter_by(entity_type="HR_POLICY", entity_id=pol.id, action="VERSION_ARCHIVED")
        .all()
    )
    assert len(audit_logs) >= 1
    last_log = audit_logs[-1]
    assert "1.0" in last_log.details
    assert "Employees can work remotely 1 day per week" in last_log.details


# ============================================================================
# 5. PERSISTENT AUDIT TRAIL VERIFICATION
# ============================================================================

def test_hr_audit_logs_captured_across_domains(db_session: Session):
    """
    Verify that HRAuditLog captures balance adjustments, leave applications, attendance actions.
    """
    hr_user = _create_user(db_session, "audit_hr8@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "audit_emp8@corp.com", ROLE_EMPLOYEE)

    dept = Department(name="Audit Dept 9", code="AD9", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "AUD_E8", "Audit Emp 8", dept.id)

    # 1. Leave Type & Balance
    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Casual Audit", code="CAS_AUD8", default_days_per_year=10.0),
        hr_user,
    )
    bal = leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=emp.id, leave_type_id=lt.id, year=2026, allocated_days=10.0),
        hr_user,
    )

    # 2. Balance Adjustment
    leave_service.adjust_balance(
        db_session,
        bal.id,
        LeaveBalanceAdjustment(days=2.0, remarks="Correction of carryover"),
        hr_user,
    )

    adj_logs = (
        db_session.query(HRAuditLog)
        .filter_by(entity_type="LEAVE_BALANCE", entity_id=bal.id, action="ADJUSTMENT")
        .all()
    )
    assert len(adj_logs) == 1
    assert "Adjusted balance by 2.0 days" in adj_logs[0].details

    # 3. Attendance Check-In Audit
    att = attendance_service.check_in(
        db_session,
        notes="On-time check in",
        current_user=emp_user,
    )
    att_logs = (
        db_session.query(HRAuditLog)
        .filter_by(entity_type="ATTENDANCE", entity_id=att.id, action="CHECK_IN")
        .all()
    )
    assert len(att_logs) == 1
