from datetime import date, datetime, timedelta, timezone
import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.seed import seed_roles_and_permissions
from app.core.roles_data import (
    ROLE_SUPER_ADMIN,
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_EMPLOYEE,
)
from app.models.user import User
from app.models.role import Role
from app.models.department import Department
from app.models.employee import Employee
from app.models.hr import (
    LeaveType,
    LeaveBalance,
    LeaveRequest,
    LeaveTransaction,
    AttendanceRecord,
    CompanyHoliday,
    ResignationRequest,
    HRPolicy,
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
from app.api.v1.hr import (
    create_leave_type,
    list_leave_types,
    update_leave_type,
    allocate_leave_balance,
    adjust_leave_balance,
    get_employee_leave_balances,
    apply_leave,
    list_leave_requests,
    get_leave_request,
    action_leave_request,
    attendance_check_in,
    attendance_check_out,
    list_attendance,
    create_holiday,
    list_holidays,
    update_holiday,
    delete_holiday,
    submit_resignation,
    get_employee_resignation,
    list_resignations,
    review_resignation,
    create_policy,
    list_policies,
    get_policy,
    update_policy,
)


def _create_user(db: Session, email: str, role_name: str, is_active: bool = True) -> User:
    seed_roles_and_permissions(db)
    user = User(email=email, hashed_password="$argon2id$v=19$mockhash", is_active=is_active)
    role = db.query(Role).filter(Role.name == role_name).first()
    if role:
        user.roles.append(role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_employee(
    db: Session,
    user: User,
    code: str,
    full_name: str,
    dept_id: int,
    manager_id: int | None = None,
) -> Employee:
    emp = Employee(
        user_id=user.id,
        employee_code=code,
        full_name=full_name,
        department_id=dept_id,
        designation="Software Engineer",
        reporting_manager_id=manager_id,
        joining_date=date(2025, 1, 1),
        employment_status="ACTIVE",
    )
    db.add(emp)
    db.commit()
    db.refresh(emp)
    return emp


# ============================================================================
# 1. LEAVE TYPE MANAGEMENT TESTS
# ============================================================================

def test_leave_type_creation_success(db_session: Session):
    hr_user = _create_user(db_session, "hr_lt@corp.com", ROLE_HR_ADMIN)
    req = LeaveTypeCreate(
        name="Casual Leave",
        code="CL",
        description="Standard casual leave",
        default_days_per_year=12.0,
        is_carry_forward_allowed=False,
    )
    result = create_leave_type(req, db=db_session, current_user=hr_user)
    assert result.id is not None
    assert result.code == "CL"
    assert result.default_days_per_year == 12.0


def test_leave_type_duplicate_code_rejected(db_session: Session):
    hr_user = _create_user(db_session, "hr_lt_dup@corp.com", ROLE_HR_ADMIN)
    req1 = LeaveTypeCreate(name="Sick Leave", code="SL", default_days_per_year=10.0)
    create_leave_type(req1, db=db_session, current_user=hr_user)

    req2 = LeaveTypeCreate(name="Other Sick Leave", code="SL", default_days_per_year=8.0)
    with pytest.raises(HTTPException) as exc:
        create_leave_type(req2, db=db_session, current_user=hr_user)
    assert exc.value.status_code == 400
    assert "already exists" in exc.value.detail


def test_leave_type_non_hr_forbidden(db_session: Session):
    emp_user = _create_user(db_session, "emp_lt@corp.com", ROLE_EMPLOYEE)
    req = LeaveTypeCreate(name="Earned Leave", code="EL", default_days_per_year=15.0)
    with pytest.raises(HTTPException) as exc:
        leave_service.create_leave_type(db_session, req, emp_user)
    assert exc.value.status_code == 403


# ============================================================================
# 2. LEAVE BALANCE & TRANSACTION LEDGER TESTS
# ============================================================================

def test_leave_balance_allocation_and_transaction_ledger(db_session: Session):
    hr_user = _create_user(db_session, "hr_bal@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "emp_bal@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="Bal Dept", code="BALD", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "EMP_BAL_1", "Bal User", dept.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Annual Leave", code="AL", default_days_per_year=15.0),
        hr_user,
    )

    alloc_req = LeaveBalanceCreate(
        employee_id=emp.id,
        leave_type_id=lt.id,
        year=2026,
        allocated_days=15.0,
        carried_forward_days=2.0,
    )
    balance = allocate_leave_balance(alloc_req, db=db_session, current_user=hr_user)
    assert balance.allocated_days == 15.0
    assert balance.carried_forward_days == 2.0
    assert balance.available_days == 17.0

    # Verify transaction ledger entry
    txs = db_session.query(LeaveTransaction).filter(LeaveTransaction.balance_id == balance.id).all()
    assert len(txs) == 1
    assert txs[0].transaction_type == "ALLOCATION"
    assert txs[0].days == 17.0
    assert txs[0].new_balance == 17.0


def test_leave_balance_manual_adjustment(db_session: Session):
    hr_user = _create_user(db_session, "hr_adj@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "emp_adj@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="Adj Dept", code="ADJD", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "EMP_ADJ_1", "Adj User", dept.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Adj Leave", code="ADJL", default_days_per_year=10.0),
        hr_user,
    )
    balance = leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=emp.id, leave_type_id=lt.id, year=2026, allocated_days=10.0),
        hr_user,
    )

    # Adjust +3 days
    adj_req = LeaveBalanceAdjustment(days=3.0, remarks="Performance reward leave credit")
    adjusted = adjust_leave_balance(balance.id, adj_req, db=db_session, current_user=hr_user)
    assert adjusted.allocated_days == 13.0
    assert adjusted.available_days == 13.0

    # Verify ledger
    txs = db_session.query(LeaveTransaction).filter(LeaveTransaction.balance_id == balance.id).all()
    assert len(txs) == 2
    assert txs[1].transaction_type == "ADJUSTMENT"
    assert txs[1].days == 3.0
    assert txs[1].new_balance == 13.0


def test_leave_balance_negative_adjustment_rejected(db_session: Session):
    hr_user = _create_user(db_session, "hr_neg@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "emp_neg@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="Neg Dept", code="NEGD", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "EMP_NEG_1", "Neg User", dept.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Neg Leave", code="NEGL", default_days_per_year=5.0),
        hr_user,
    )
    balance = leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=emp.id, leave_type_id=lt.id, year=2026, allocated_days=5.0),
        hr_user,
    )

    # Attempt to deduct 10 days from 5 days balance
    adj_req = LeaveBalanceAdjustment(days=-10.0, remarks="Excess deduction")
    with pytest.raises(HTTPException) as exc:
        adjust_leave_balance(balance.id, adj_req, db=db_session, current_user=hr_user)
    assert exc.value.status_code == 400
    assert "negative" in exc.value.detail


# ============================================================================
# 3. LEAVE APPLICATION & OVERLAPPING PREVENTIONS
# ============================================================================

def test_leave_application_and_overlapping_prevention(db_session: Session):
    hr_user = _create_user(db_session, "hr_app@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "emp_app@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="App Dept", code="APPD", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "EMP_APP_1", "App User", dept.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Vacation", code="VAC", default_days_per_year=20.0),
        hr_user,
    )
    leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=emp.id, leave_type_id=lt.id, year=2026, allocated_days=20.0),
        hr_user,
    )

    # Apply leave for June 1 to June 5 (5 days)
    req1 = LeaveRequestCreate(
        leave_type_id=lt.id,
        start_date=date(2026, 6, 1),
        end_date=date(2026, 6, 5),
        reason="Family vacation",
    )
    app1 = apply_leave(req1, db=db_session, current_user=emp_user)
    assert app1.status == "PENDING"
    assert app1.days_count == 5.0

    # Overlapping application (June 4 to June 8) must be rejected
    req2 = LeaveRequestCreate(
        leave_type_id=lt.id,
        start_date=date(2026, 6, 4),
        end_date=date(2026, 6, 8),
        reason="Overlapping vacation",
    )
    with pytest.raises(HTTPException) as exc:
        apply_leave(req2, db=db_session, current_user=emp_user)
    assert exc.value.status_code == 400
    assert "overlaps" in exc.value.detail


def test_leave_application_insufficient_balance_rejected(db_session: Session):
    hr_user = _create_user(db_session, "hr_ins@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "emp_ins@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="Ins Dept", code="INSD", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "EMP_INS_1", "Ins User", dept.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Short Leave", code="SHL", default_days_per_year=2.0),
        hr_user,
    )
    leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=emp.id, leave_type_id=lt.id, year=2026, allocated_days=2.0),
        hr_user,
    )

    # Apply for 5 days with 2 days available
    req = LeaveRequestCreate(
        leave_type_id=lt.id,
        start_date=date(2026, 7, 1),
        end_date=date(2026, 7, 5),
        reason="Extended trip",
    )
    with pytest.raises(HTTPException) as exc:
        apply_leave(req, db=db_session, current_user=emp_user)
    assert exc.value.status_code == 400
    assert "Insufficient leave balance" in exc.value.detail


def test_leave_application_invalid_date_order_rejected(db_session: Session):
    hr_user = _create_user(db_session, "hr_ord@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "emp_ord@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="Ord Dept", code="ORDD", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "EMP_ORD_1", "Ord User", dept.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Ord Leave", code="ORDL", default_days_per_year=10.0),
        hr_user,
    )
    leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=emp.id, leave_type_id=lt.id, year=2026, allocated_days=10.0),
        hr_user,
    )

    # Start date after end date
    req = LeaveRequestCreate(
        leave_type_id=lt.id,
        start_date=date(2026, 8, 10),
        end_date=date(2026, 8, 5),
        reason="Backwards travel",
    )
    with pytest.raises(HTTPException) as exc:
        apply_leave(req, db=db_session, current_user=emp_user)
    assert exc.value.status_code == 400
    assert "start date cannot be after end date" in exc.value.detail


# ============================================================================
# 4. LEAVE APPROVAL, REJECTION & CANCELLATION WORKFLOWS
# ============================================================================

def test_employee_cannot_approve_own_leave(db_session: Session):
    hr_user = _create_user(db_session, "hr_self_app@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "emp_self_app@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="Self Dept", code="SELFD", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "EMP_SELF_1", "Self User", dept.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Personal", code="PER", default_days_per_year=10.0),
        hr_user,
    )
    leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=emp.id, leave_type_id=lt.id, year=2026, allocated_days=10.0),
        hr_user,
    )

    req = leave_service.apply_leave(
        db_session,
        LeaveRequestCreate(
            leave_type_id=lt.id,
            start_date=date(2026, 9, 1),
            end_date=date(2026, 9, 2),
            reason="Personal work",
        ),
        emp_user,
    )

    # Employee tries to self-approve
    with pytest.raises(HTTPException) as exc:
        action_leave_request(
            req.id,
            LeaveRequestAction(status="APPROVED"),
            db=db_session,
            current_user=emp_user,
        )
    assert exc.value.status_code == 403
    assert "cannot approve" in exc.value.detail


def test_manager_approval_and_balance_deduction_exactly_once(db_session: Session):
    hr_user = _create_user(db_session, "hr_mgr_app@corp.com", ROLE_HR_ADMIN)
    mgr_user = _create_user(db_session, "mgr_app@corp.com", ROLE_MANAGER)
    emp_user = _create_user(db_session, "sub_app@corp.com", ROLE_EMPLOYEE)

    dept = Department(name="Mgr Dept", code="MGRD", is_active=True)
    db_session.add(dept)
    db_session.commit()

    mgr_emp = _create_employee(db_session, mgr_user, "MGR_1", "Manager One", dept.id)
    sub_emp = _create_employee(db_session, emp_user, "SUB_1", "Subordinate One", dept.id, manager_id=mgr_emp.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Casual", code="CAS", default_days_per_year=10.0),
        hr_user,
    )
    balance = leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=sub_emp.id, leave_type_id=lt.id, year=2026, allocated_days=10.0),
        hr_user,
    )

    req = leave_service.apply_leave(
        db_session,
        LeaveRequestCreate(
            leave_type_id=lt.id,
            start_date=date(2026, 10, 1),
            end_date=date(2026, 10, 3),
            reason="Conference",
        ),
        emp_user,
    )
    assert req.days_count == 3.0

    # Balance has pending_days = 3.0, used_days = 0.0, available = 7.0
    db_session.refresh(balance)
    assert balance.pending_days == 3.0
    assert balance.used_days == 0.0
    assert balance.available_days == 7.0

    # Manager approves
    approved = action_leave_request(
        req.id,
        LeaveRequestAction(status="APPROVED"),
        db=db_session,
        current_user=mgr_user,
    )
    assert approved.status == "APPROVED"
    assert approved.action_by_user_id == mgr_user.id
    assert approved.action_at is not None

    # Balance deduction checked
    db_session.refresh(balance)
    assert balance.pending_days == 0.0
    assert balance.used_days == 3.0
    assert balance.available_days == 7.0

    # Verify ledger deduction entry
    tx = (
        db_session.query(LeaveTransaction)
        .filter(LeaveTransaction.balance_id == balance.id, LeaveTransaction.transaction_type == "DEDUCTION")
        .first()
    )
    assert tx is not None
    assert tx.days == -3.0
    assert tx.reference_id == req.id

    # Duplicate approval must be rejected (cannot re-approve already approved request)
    with pytest.raises(HTTPException) as exc:
        action_leave_request(
            req.id,
            LeaveRequestAction(status="APPROVED"),
            db=db_session,
            current_user=mgr_user,
        )
    assert exc.value.status_code == 400
    assert "already APPROVED" in exc.value.detail


def test_manager_rejection_requires_reason(db_session: Session):
    hr_user = _create_user(db_session, "hr_rej@corp.com", ROLE_HR_ADMIN)
    mgr_user = _create_user(db_session, "mgr_rej@corp.com", ROLE_MANAGER)
    emp_user = _create_user(db_session, "sub_rej@corp.com", ROLE_EMPLOYEE)

    dept = Department(name="Rej Dept", code="REJD", is_active=True)
    db_session.add(dept)
    db_session.commit()

    mgr_emp = _create_employee(db_session, mgr_user, "MGR_REJ", "Manager Rej", dept.id)
    sub_emp = _create_employee(db_session, emp_user, "SUB_REJ", "Subordinate Rej", dept.id, manager_id=mgr_emp.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Casual Rej", code="CASR", default_days_per_year=10.0),
        hr_user,
    )
    balance = leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=sub_emp.id, leave_type_id=lt.id, year=2026, allocated_days=10.0),
        hr_user,
    )

    req = leave_service.apply_leave(
        db_session,
        LeaveRequestCreate(
            leave_type_id=lt.id,
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 2),
            reason="Trip",
        ),
        emp_user,
    )

    # Rejection without reason fails
    with pytest.raises(HTTPException) as exc:
        action_leave_request(
            req.id,
            LeaveRequestAction(status="REJECTED", rejection_reason=""),
            db=db_session,
            current_user=mgr_user,
        )
    assert exc.value.status_code == 400
    assert "Rejection reason is required" in exc.value.detail

    # Rejection with reason succeeds and restores pending days
    rejected = action_leave_request(
        req.id,
        LeaveRequestAction(status="REJECTED", rejection_reason="Critical sprint release scheduled"),
        db=db_session,
        current_user=mgr_user,
    )
    assert rejected.status == "REJECTED"
    assert rejected.rejection_reason == "Critical sprint release scheduled"

    db_session.refresh(balance)
    assert balance.pending_days == 0.0
    assert balance.used_days == 0.0
    assert balance.available_days == 10.0


def test_unrelated_manager_cannot_approve_leave(db_session: Session):
    hr_user = _create_user(db_session, "hr_unrel@corp.com", ROLE_HR_ADMIN)
    mgr_a = _create_user(db_session, "mgr_a@corp.com", ROLE_MANAGER)
    mgr_b = _create_user(db_session, "mgr_b@corp.com", ROLE_MANAGER)
    emp_user = _create_user(db_session, "sub_a@corp.com", ROLE_EMPLOYEE)

    dept = Department(name="Unrel Dept", code="UNRD", is_active=True)
    db_session.add(dept)
    db_session.commit()

    emp_mgr_a = _create_employee(db_session, mgr_a, "MGR_A", "Manager A", dept.id)
    _create_employee(db_session, mgr_b, "MGR_B", "Manager B", dept.id)
    sub_emp = _create_employee(db_session, emp_user, "SUB_A", "Subordinate A", dept.id, manager_id=emp_mgr_a.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Casual Unrel", code="CASU", default_days_per_year=10.0),
        hr_user,
    )
    leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=sub_emp.id, leave_type_id=lt.id, year=2026, allocated_days=10.0),
        hr_user,
    )

    req = leave_service.apply_leave(
        db_session,
        LeaveRequestCreate(
            leave_type_id=lt.id,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 2),
            reason="Trip",
        ),
        emp_user,
    )

    # Manager B attempts to approve Subordinate A (not reporting to B)
    with pytest.raises(HTTPException) as exc:
        action_leave_request(
            req.id,
            LeaveRequestAction(status="APPROVED"),
            db=db_session,
            current_user=mgr_b,
        )
    assert exc.value.status_code == 403
    assert "reporting subordinates" in exc.value.detail


def test_leave_cancellation_workflow_and_reversal(db_session: Session):
    hr_user = _create_user(db_session, "hr_canc@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "emp_canc@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="Canc Dept", code="CANCD", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "EMP_CANC_1", "Canc User", dept.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Casual Canc", code="CASC", default_days_per_year=10.0),
        hr_user,
    )
    balance = leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=emp.id, leave_type_id=lt.id, year=2026, allocated_days=10.0),
        hr_user,
    )

    # Apply & Approve
    req = leave_service.apply_leave(
        db_session,
        LeaveRequestCreate(
            leave_type_id=lt.id,
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 12),
            reason="Events",
        ),
        emp_user,
    )
    leave_service.action_leave(
        db_session,
        req.id,
        LeaveRequestAction(status="APPROVED"),
        hr_user,
    )

    db_session.refresh(balance)
    assert balance.used_days == 3.0
    assert balance.available_days == 7.0

    # Employee cancels after approval
    cancelled = action_leave_request(
        req.id,
        LeaveRequestAction(status="CANCELLED"),
        db=db_session,
        current_user=emp_user,
    )
    assert cancelled.status == "CANCELLED"

    # Verify balance restored and reversal ledger transaction recorded
    db_session.refresh(balance)
    assert balance.used_days == 0.0
    assert balance.available_days == 10.0

    reversal_tx = (
        db_session.query(LeaveTransaction)
        .filter(LeaveTransaction.balance_id == balance.id, LeaveTransaction.transaction_type == "REVERSAL")
        .first()
    )
    assert reversal_tx is not None
    assert reversal_tx.days == 3.0
    assert reversal_tx.new_balance == 10.0


# ============================================================================
# 5. ATTENDANCE MANAGEMENT TESTS
# ============================================================================

def test_attendance_check_in_and_duplicate_prevention(db_session: Session):
    emp_user = _create_user(db_session, "emp_att@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="Att Dept", code="ATTD", is_active=True)
    db_session.add(dept)
    db_session.commit()
    _create_employee(db_session, emp_user, "EMP_ATT_1", "Att User", dept.id)

    # First check-in succeeds
    record = attendance_check_in(None, db=db_session, current_user=emp_user)
    assert record.id is not None
    assert record.status == "PRESENT"
    assert record.check_in is not None
    assert record.check_out is None

    # Duplicate check-in on same day fails
    with pytest.raises(HTTPException) as exc:
        attendance_check_in(None, db=db_session, current_user=emp_user)
    assert exc.value.status_code == 400
    assert "already recorded" in exc.value.detail


def test_attendance_check_out_and_work_hours_calculation(db_session: Session):
    emp_user = _create_user(db_session, "emp_co@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="CO Dept", code="COD", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "EMP_CO_1", "CO User", dept.id)

    # Attempt check-out before check-in fails
    with pytest.raises(HTTPException) as exc:
        attendance_check_out(None, db=db_session, current_user=emp_user)
    assert exc.value.status_code == 400
    assert "without prior check-in" in exc.value.detail

    # Create check-in 8 hours ago
    today = datetime.now(timezone.utc).date()
    eight_hours_ago = datetime.now(timezone.utc) - timedelta(hours=8)
    rec = AttendanceRecord(
        employee_id=emp.id,
        date=today,
        check_in=eight_hours_ago,
        status="PRESENT",
    )
    db_session.add(rec)
    db_session.commit()

    # Perform check-out
    co_result = attendance_check_out(None, db=db_session, current_user=emp_user)
    assert co_result.check_out is not None
    assert co_result.work_hours is not None
    assert co_result.work_hours >= 7.9 and co_result.work_hours <= 8.1

    # Second check-out fails
    with pytest.raises(HTTPException) as exc:
        attendance_check_out(None, db=db_session, current_user=emp_user)
    assert exc.value.status_code == 400
    assert "Already checked out" in exc.value.detail


# ============================================================================
# 6. COMPANY HOLIDAYS TESTS
# ============================================================================

def test_company_holiday_crud_and_duplicate_prevention(db_session: Session):
    hr_user = _create_user(db_session, "hr_hol@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "emp_hol@corp.com", ROLE_EMPLOYEE)

    h_date = date(2026, 12, 25)
    req = CompanyHolidayCreate(name="Christmas Day", date=h_date, description="Global Holiday")

    # HR Admin creates holiday
    holiday = create_holiday(req, db=db_session, current_user=hr_user)
    assert holiday.id is not None
    assert holiday.year == 2026

    # Duplicate holiday on same date for entire company rejected
    with pytest.raises(HTTPException) as exc:
        create_holiday(req, db=db_session, current_user=hr_user)
    assert exc.value.status_code == 400
    assert "already exists" in exc.value.detail

    # Non-HR user forbidden from creating holiday
    with pytest.raises(HTTPException) as exc:
        holiday_service.create_holiday(db_session, req, emp_user)
    assert exc.value.status_code == 403

    # Listing holidays
    holidays = list_holidays(year=2026, db=db_session, current_user=emp_user)
    assert any(h.name == "Christmas Day" for h in holidays)

    # Delete holiday
    delete_holiday(holiday.id, db=db_session, current_user=hr_user)
    remaining = list_holidays(year=2026, db=db_session, current_user=emp_user)
    assert not any(h.id == holiday.id for h in remaining)


# ============================================================================
# 7. RESIGNATION MANAGEMENT TESTS
# ============================================================================

def test_resignation_workflow_and_employee_status(db_session: Session):
    hr_user = _create_user(db_session, "hr_res@corp.com", ROLE_HR_ADMIN)
    mgr_user = _create_user(db_session, "mgr_res@corp.com", ROLE_MANAGER)
    emp_user = _create_user(db_session, "sub_res@corp.com", ROLE_EMPLOYEE)

    dept = Department(name="Res Dept", code="RESD", is_active=True)
    db_session.add(dept)
    db_session.commit()

    mgr_emp = _create_employee(db_session, mgr_user, "MGR_RES", "Manager Res", dept.id)
    sub_emp = _create_employee(db_session, emp_user, "SUB_RES", "Subordinate Res", dept.id, manager_id=mgr_emp.id)

    # Employee submits resignation
    proposed_lwd = date.today() + timedelta(days=30)
    sub_req = ResignationSubmitRequest(
        proposed_last_working_day=proposed_lwd,
        reason="Career progression",
    )
    res = submit_resignation(sub_req, db=db_session, current_user=emp_user)
    assert res.status == "SUBMITTED"
    assert res.employee_id == sub_emp.id

    # Employee remains ACTIVE on submit (no premature deactivation)
    db_session.refresh(sub_emp)
    assert sub_emp.employment_status == "ACTIVE"

    # Manager reviews and sets UNDER_REVIEW
    mgr_review = ResignationReviewRequest(
        status="UNDER_REVIEW",
        manager_feedback="Understood, discussing handover plan",
    )
    res_under_review = review_resignation(res.id, mgr_review, db=db_session, current_user=mgr_user)
    assert res_under_review.status == "UNDER_REVIEW"
    assert res_under_review.manager_feedback == "Understood, discussing handover plan"

    # HR Admin approves and confirms last working day
    confirmed_lwd = proposed_lwd
    hr_review = ResignationReviewRequest(
        status="APPROVED",
        hr_feedback="Resignation approved. Begin exit clearance.",
        confirmed_last_working_day=confirmed_lwd,
    )
    approved_res = review_resignation(res.id, hr_review, db=db_session, current_user=hr_user)
    assert approved_res.status == "APPROVED"
    assert approved_res.confirmed_last_working_day == confirmed_lwd

    # Complete formalities and set status COMPLETED -> updates employee status to RESIGNED
    complete_review = ResignationReviewRequest(
        status="COMPLETED",
        exit_interview_completed=True,
        company_assets_returned=True,
    )
    completed_res = review_resignation(res.id, complete_review, db=db_session, current_user=hr_user)
    assert completed_res.status == "COMPLETED"
    assert completed_res.exit_interview_completed is True
    assert completed_res.company_assets_returned is True

    db_session.refresh(sub_emp)
    assert sub_emp.employment_status == "RESIGNED"


def test_resignation_withdrawal_by_employee(db_session: Session):
    emp_user = _create_user(db_session, "emp_with@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="With Dept", code="WITHD", is_active=True)
    db_session.add(dept)
    db_session.commit()
    _create_employee(db_session, emp_user, "EMP_WITH_1", "With User", dept.id)

    # Submit
    res = submit_resignation(
        ResignationSubmitRequest(proposed_last_working_day=date.today() + timedelta(days=30), reason="Family reasons"),
        db=db_session,
        current_user=emp_user,
    )
    assert res.status == "SUBMITTED"

    # Withdraw
    withdrawn = review_resignation(
        res.id,
        ResignationReviewRequest(status="WITHDRAWN"),
        db=db_session,
        current_user=emp_user,
    )
    assert withdrawn.status == "WITHDRAWN"


# ============================================================================
# 8. HR POLICIES TESTS
# ============================================================================

def test_hr_policy_lifecycle_and_visibility(db_session: Session):
    hr_user = _create_user(db_session, "hr_pol@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "emp_pol@corp.com", ROLE_EMPLOYEE)

    req = HRPolicyCreate(
        title="Remote Work Policy",
        code="POL-REMOTE-01",
        category="Workplace",
        description="Guidelines for remote and hybrid work",
        content="All full-time employees are eligible for up to 2 remote days per week.",
        effective_date=date(2026, 1, 1),
        version="1.0",
        is_active=True,
    )

    policy = create_policy(req, db=db_session, current_user=hr_user)
    assert policy.id is not None
    assert policy.code == "POL-REMOTE-01"

    # Duplicate code rejected
    with pytest.raises(HTTPException) as exc:
        create_policy(req, db=db_session, current_user=hr_user)
    assert exc.value.status_code == 400
    assert "already exists" in exc.value.detail

    # Employee can view active policy
    pol = get_policy(policy.id, db=db_session, current_user=emp_user)
    assert pol.title == "Remote Work Policy"

    # Deactivate policy
    update_policy(
        policy.id,
        HRPolicyUpdate(is_active=False),
        db=db_session,
        current_user=hr_user,
    )

    # Normal employee cannot view inactive policy (404)
    with pytest.raises(HTTPException) as exc:
        get_policy(policy.id, db=db_session, current_user=emp_user)
    assert exc.value.status_code == 404

    # HR Admin can still view inactive policy
    admin_view = get_policy(policy.id, db=db_session, current_user=hr_user)
    assert admin_view.is_active is False
