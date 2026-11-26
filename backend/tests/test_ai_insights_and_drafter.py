"""
Phase 7 - Step 4: Operational Insights & Generative Email Drafter Test Suite
Tests:
1. Operational metrics calculation: Attendance, Leave Utilization, Pending Approvals, Department breakdown.
2. RBAC Data Isolation: Employee vs Manager vs HR/Admin access scopes.
3. Empty database & missing data handling (0 division prevention, limitation notes).
4. Generative Email Drafter: LEAVE_REQUEST, APPROVAL_NOTIFICATION, REJECTION_NOTIFICATION, HR_ANNOUNCEMENT.
5. Invariant verification: is_ai_draft is True, auto_sent is False (Strictly No Automatic Dispatch).
6. RBAC on Drafter: Regular employees cannot draft HR announcements or manager approvals (403 Forbidden).
7. Unauthenticated access enforcement (401 Unauthorized).
"""

import pytest
from datetime import date, datetime
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.database.session import get_db
from app.models.user import User
from app.models.role import Role
from app.models.employee import Employee
from app.models.department import Department
from app.models.hr import LeaveType, LeaveBalance, LeaveRequest, AttendanceRecord, HRPolicy
from app.core.roles_data import ROLE_EMPLOYEE, ROLE_MANAGER, ROLE_HR_ADMIN, ROLE_SUPER_ADMIN
from app.core.security import create_access_token
from app.services.ai.insights_service import insights_service
from app.services.ai.drafter_service import drafter_service
from app.schemas.drafter import EmailDraftGenerateRequest


@pytest.fixture
def client(db_session: Session):
    app.dependency_overrides[get_db] = lambda: db_session
    c = TestClient(app, raise_server_exceptions=True)
    yield c
    app.dependency_overrides.clear()


@pytest.fixture
def setup_insights_environment(db_session: Session):
    """Sets up Departments, Roles, Users (Employee, Manager, HR Admin), Balances, Attendance, and Policy."""
    # 1. Departments
    dept_eng = Department(name="Engineering", code="ENG")
    dept_hr = Department(name="Human Resources", code="HR")
    db_session.add_all([dept_eng, dept_hr])
    db_session.flush()

    # 2. Roles
    role_emp = db_session.query(Role).filter_by(name=ROLE_EMPLOYEE).first()
    if not role_emp:
        role_emp = Role(name=ROLE_EMPLOYEE, description="Employee role")
        db_session.add(role_emp)

    role_mgr = db_session.query(Role).filter_by(name=ROLE_MANAGER).first()
    if not role_mgr:
        role_mgr = Role(name=ROLE_MANAGER, description="Manager role")
        db_session.add(role_mgr)

    role_admin = db_session.query(Role).filter_by(name=ROLE_HR_ADMIN).first()
    if not role_admin:
        role_admin = Role(name=ROLE_HR_ADMIN, description="HR Admin role")
        db_session.add(role_admin)
    db_session.flush()

    # 3. Manager User & Employee
    mgr_user = User(email="manager_insights@corp.com", hashed_password="pw", is_active=True)
    mgr_user.roles.append(role_mgr)
    db_session.add(mgr_user)
    db_session.flush()

    mgr_emp = Employee(
        user_id=mgr_user.id,
        first_name="Diana",
        last_name="Prince",
        full_name="Diana Prince",
        work_email="diana.prince@corp.com",
        employee_code="EMP-MGR-99",
        department_id=dept_eng.id,
        joining_date=date(2022, 1, 1),
        employment_status="ACTIVE",
    )
    db_session.add(mgr_emp)
    db_session.flush()

    # 4. Regular Employee User & Employee (reports to Diana Prince)
    emp_user = User(email="employee_insights@corp.com", hashed_password="pw", is_active=True)
    emp_user.roles.append(role_emp)
    db_session.add(emp_user)
    db_session.flush()

    emp = Employee(
        user_id=emp_user.id,
        first_name="Peter",
        last_name="Parker",
        full_name="Peter Parker",
        work_email="peter.parker@corp.com",
        employee_code="EMP-ENG-101",
        department_id=dept_eng.id,
        reporting_manager_id=mgr_emp.id,
        joining_date=date(2024, 3, 1),
        employment_status="ACTIVE",
    )
    db_session.add(emp)
    db_session.flush()

    # 5. HR Admin User & Employee
    hr_user = User(email="hr_insights@corp.com", hashed_password="pw", is_active=True)
    hr_user.roles.append(role_admin)
    db_session.add(hr_user)
    db_session.flush()

    hr_emp = Employee(
        user_id=hr_user.id,
        first_name="Bruce",
        last_name="Wayne",
        full_name="Bruce Wayne",
        work_email="bruce.wayne@corp.com",
        employee_code="EMP-HR-001",
        department_id=dept_hr.id,
        joining_date=date(2020, 1, 1),
        employment_status="ACTIVE",
    )
    db_session.add(hr_emp)
    db_session.flush()

    # 6. Leave Types & Balances
    lt_vacation = LeaveType(name="Annual Leave", code="AL", default_days_per_year=20, is_active=True)
    lt_sick = LeaveType(name="Sick Leave", code="SL", default_days_per_year=10, is_active=True)
    db_session.add_all([lt_vacation, lt_sick])
    db_session.flush()

    # Peter Parker balances: 20 allocated, 4 used, 2 pending -> 14 available
    bal_peter = LeaveBalance(
        employee_id=emp.id,
        leave_type_id=lt_vacation.id,
        year=2026,
        allocated_days=20.0,
        carried_forward_days=0.0,
        used_days=4.0,
        pending_days=2.0,
    )
    # Diana Prince balances: 25 allocated, 5 used, 0 pending -> 20 available
    bal_diana = LeaveBalance(
        employee_id=mgr_emp.id,
        leave_type_id=lt_vacation.id,
        year=2026,
        allocated_days=25.0,
        carried_forward_days=0.0,
        used_days=5.0,
        pending_days=0.0,
    )
    db_session.add_all([bal_peter, bal_diana])

    # 7. Leave Request: Peter requests 2 days (PENDING)
    lr_peter = LeaveRequest(
        employee_id=emp.id,
        leave_type_id=lt_vacation.id,
        start_date=date(2026, 12, 10),
        end_date=date(2026, 12, 11),
        days_count=2.0,
        status="PENDING",
        reason="Attending science expo",
    )
    db_session.add(lr_peter)

    # 8. Attendance Records:
    # Peter: 2 records (1 PRESENT 8.0 hrs, 1 HALF_DAY 4.0 hrs)
    att_1 = AttendanceRecord(
        employee_id=emp.id,
        date=date(2026, 11, 20),
        status="PRESENT",
        check_in=datetime(2026, 11, 20, 9, 0, 0),
        check_out=datetime(2026, 11, 20, 17, 0, 0),
        work_hours=8.0,
        is_late=False,
        is_early_departure=False,
    )
    att_2 = AttendanceRecord(
        employee_id=emp.id,
        date=date(2026, 11, 21),
        status="HALF_DAY",
        check_in=datetime(2026, 11, 21, 9, 30, 0),
        check_out=datetime(2026, 11, 21, 13, 30, 0),
        work_hours=4.0,
        is_late=True,
        is_early_departure=True,
    )
    db_session.add_all([att_1, att_2])

    # 9. HR Policy
    pol = HRPolicy(
        title="Annual Leave & Carryover Policy",
        code="POL-LEAVE-01",
        category="LEAVE",
        description="Official carryover guidelines",
        content="Employees may carry over up to 5 days of unused annual leave into the next calendar year.",
        effective_date=date(2024, 1, 1),
        version="1.0",
        is_active=True,
    )
    db_session.add(pol)
    db_session.commit()

    return {
        "dept_eng": dept_eng,
        "dept_hr": dept_hr,
        "emp_user": emp_user,
        "emp": emp,
        "mgr_user": mgr_user,
        "mgr_emp": mgr_emp,
        "hr_user": hr_user,
        "hr_emp": hr_emp,
        "leave_request": lr_peter,
        "policy": pol,
    }


# ============================================================================
# PART A: OPERATIONAL INSIGHTS TESTS
# ============================================================================

def test_employee_operational_insights_scope(db_session: Session, setup_insights_environment):
    """Verify regular employee only sees personal metrics and cannot access org/department summaries."""
    data = setup_insights_environment
    emp_user = data["emp_user"]

    insights = insights_service.get_insights(db_session, emp_user)
    assert insights.scope == "EMPLOYEE"
    assert insights.department_summaries is None  # Strict PII boundary
    assert insights.pending_approvals_count == 0  # Regular employee has no subordinate approval queue

    # Personal attendance
    assert insights.attendance.total_records == 2
    assert insights.attendance.present_count == 1
    assert insights.attendance.half_day_count == 1
    assert insights.attendance.late_arrivals_count == 1
    assert insights.attendance.total_work_hours == 12.0
    assert insights.attendance.average_work_hours == 6.0

    # Personal leave balance (Peter: 20 allocated, 4 used, 2 pending -> 14 available, 20% utilization)
    assert insights.leave_utilization.total_allocated_days == 20.0
    assert insights.leave_utilization.total_used_days == 4.0
    assert insights.leave_utilization.total_available_days == 14.0
    assert insights.leave_utilization.utilization_rate_percentage == 20.0


def test_manager_operational_insights_scope(db_session: Session, setup_insights_environment):
    """Verify manager sees reporting subordinates' pending approvals and team metrics."""
    data = setup_insights_environment
    mgr_user = data["mgr_user"]

    insights = insights_service.get_insights(db_session, mgr_user)
    assert insights.scope == "MANAGER"
    assert insights.department_summaries is None  # Manager does not get full org department breakdown

    # Pending approvals includes Peter Parker's request
    assert insights.pending_approvals_count == 1
    assert insights.pending_approvals[0].employee_name == "Peter Parker"
    assert insights.pending_approvals[0].days_count == 2.0


def test_hr_admin_operational_insights_scope(db_session: Session, setup_insights_environment):
    """Verify HR Admin receives organization-wide metrics including department operational summaries."""
    data = setup_insights_environment
    hr_user = data["hr_user"]

    insights = insights_service.get_insights(db_session, hr_user)
    assert insights.scope == "ORGANIZATION"
    assert insights.department_summaries is not None
    assert len(insights.department_summaries) == 2  # Engineering and HR

    dept_codes = [d.department_code for d in insights.department_summaries]
    assert "ENG" in dept_codes
    assert "HR" in dept_codes

    eng_dept = next(d for d in insights.department_summaries if d.department_code == "ENG")
    assert eng_dept.headcount == 2  # Diana and Peter
    assert eng_dept.total_leave_days_used == 9.0  # 4.0 (Peter) + 5.0 (Diana)


def test_empty_database_operational_insights_handling(db_session: Session):
    """Verify graceful handling when database has no records (no division by zero)."""
    user = User(email="empty_test@corp.com", hashed_password="pw", is_active=True)
    db_session.add(user)
    db_session.commit()

    insights = insights_service.get_insights(db_session, user)
    assert insights.scope == "EMPLOYEE"
    assert insights.attendance.total_records == 0
    assert insights.attendance.average_work_hours == 0.0
    assert insights.leave_utilization.total_allocated_days == 0.0
    assert insights.leave_utilization.utilization_rate_percentage == 0.0
    assert len(insights.data_limitations) > 0


# ============================================================================
# PART B: GENERATIVE EMAIL DRAFTER TESTS
# ============================================================================

def test_generate_leave_request_draft(db_session: Session, setup_insights_environment):
    """Verify employee can draft a leave request grounded in database record."""
    data = setup_insights_environment
    emp_user = data["emp_user"]
    lr = data["leave_request"]

    req = EmailDraftGenerateRequest(
        draft_type="LEAVE_REQUEST",
        leave_request_id=lr.id,
        additional_context="Please approve as soon as possible.",
    )
    draft = drafter_service.generate_draft(db_session, req, emp_user)

    assert draft.is_ai_draft is True
    assert draft.auto_sent is False  # STRICT SAFETY INVARIANT
    assert "NOT been sent" in draft.disclaimer
    assert draft.grounded_facts["employee_name"] == "Peter Parker"
    assert draft.grounded_facts["days_count"] == 2.0
    assert len(draft.subject) > 0
    assert len(draft.body) > 0


def test_generate_approval_notification_draft_as_manager(db_session: Session, setup_insights_environment):
    """Verify manager can draft an approval notification for subordinate."""
    data = setup_insights_environment
    mgr_user = data["mgr_user"]
    lr = data["leave_request"]

    req = EmailDraftGenerateRequest(
        draft_type="APPROVAL_NOTIFICATION",
        leave_request_id=lr.id,
    )
    draft = drafter_service.generate_draft(db_session, req, mgr_user)

    assert draft.is_ai_draft is True
    assert draft.auto_sent is False
    assert draft.draft_type == "APPROVAL_NOTIFICATION"
    assert "peter.parker@corp.com" in draft.recipient_to
    assert len(draft.body) > 0


def test_generate_rejection_notification_draft_as_manager(db_session: Session, setup_insights_environment):
    """Verify manager can draft a rejection notification with reason."""
    data = setup_insights_environment
    mgr_user = data["mgr_user"]
    lr = data["leave_request"]

    req = EmailDraftGenerateRequest(
        draft_type="REJECTION_NOTIFICATION",
        leave_request_id=lr.id,
        additional_context="Critical project deadline during this window.",
    )
    draft = drafter_service.generate_draft(db_session, req, mgr_user)

    assert draft.is_ai_draft is True
    assert draft.auto_sent is False
    assert draft.draft_type == "REJECTION_NOTIFICATION"


def test_generate_hr_announcement_draft_as_admin(db_session: Session, setup_insights_environment):
    """Verify HR Admin can draft an organizational announcement citing an HR policy."""
    data = setup_insights_environment
    hr_user = data["hr_user"]

    req = EmailDraftGenerateRequest(
        draft_type="HR_ANNOUNCEMENT",
        policy_code="POL-LEAVE-01",
        announcement_topic="Annual Leave Carryover Deadline Reminder",
    )
    draft = drafter_service.generate_draft(db_session, req, hr_user)

    assert draft.is_ai_draft is True
    assert draft.auto_sent is False
    assert draft.draft_type == "HR_ANNOUNCEMENT"
    assert draft.grounded_facts["policy_code"] == "POL-LEAVE-01"
    assert "Annual Leave & Carryover Policy" in draft.grounded_facts["policy_title"]


def test_regular_employee_forbidden_from_admin_or_manager_drafts(db_session: Session, setup_insights_environment):
    """Verify RBAC prevents regular employee from generating HR announcements or approvals."""
    data = setup_insights_environment
    emp_user = data["emp_user"]
    lr = data["leave_request"]

    # 1. Attempt HR Announcement as Employee -> 403 Forbidden
    with pytest.raises(Exception) as exc_info:
        drafter_service.generate_draft(
            db_session,
            EmailDraftGenerateRequest(draft_type="HR_ANNOUNCEMENT"),
            emp_user,
        )
    assert "403" in str(exc_info.value) or exc_info.value.status_code == 403

    # 2. Attempt Manager Approval as Employee -> 403 Forbidden
    with pytest.raises(Exception) as exc_mgr:
        drafter_service.generate_draft(
            db_session,
            EmailDraftGenerateRequest(draft_type="APPROVAL_NOTIFICATION", leave_request_id=lr.id),
            emp_user,
        )
    assert "403" in str(exc_mgr.value) or exc_mgr.value.status_code == 403


# ============================================================================
# API ENDPOINT INTEGRATION TESTS
# ============================================================================

def test_api_insights_endpoint(client: TestClient, db_session: Session, setup_insights_environment):
    """Test GET /api/v1/ai/insights returns 200 with authenticated user."""
    data = setup_insights_environment
    emp_user = data["emp_user"]
    token = create_access_token(emp_user.id)

    resp = client.get("/api/v1/ai/insights", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    res_data = resp.json()
    assert res_data["scope"] == "EMPLOYEE"
    assert "attendance" in res_data
    assert "leave_utilization" in res_data


def test_api_email_draft_endpoint(client: TestClient, db_session: Session, setup_insights_environment):
    """Test POST /api/v1/ai/email-draft returns 200 with generated draft."""
    data = setup_insights_environment
    emp_user = data["emp_user"]
    token = create_access_token(emp_user.id)
    lr = data["leave_request"]

    payload = {
        "draft_type": "LEAVE_REQUEST",
        "leave_request_id": lr.id,
    }
    resp = client.post("/api/v1/ai/email-draft", json=payload, headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    res_data = resp.json()
    assert res_data["is_ai_draft"] is True
    assert res_data["auto_sent"] is False
    assert "subject" in res_data
    assert "body" in res_data


def test_api_unauthenticated_requests_receive_401(client: TestClient):
    """Test unauthenticated calls to insights and email-draft receive 401."""
    resp_insights = client.get("/api/v1/ai/insights")
    assert resp_insights.status_code == 401

    resp_draft = client.post("/api/v1/ai/email-draft", json={"draft_type": "LEAVE_REQUEST"})
    assert resp_draft.status_code == 401
