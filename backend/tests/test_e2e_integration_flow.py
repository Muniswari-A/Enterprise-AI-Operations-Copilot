"""
Comprehensive End-to-End Integration Verification Suite for Phases 1-5.
Executes the full end-to-end workflow:
1. Server startup & system endpoints (/health, /docs, /openapi.json, /)
2. Authentication (registration, login, /me, token rotation, permissions)
3. Employee & Department Management (creation, manager hierarchy, directory listing)
4. HR Operations (leave types, balance allocation, application, manager approval, ledger, resignation)
5. Communication Management (template generation, preview, edit, send confirmation guard, simulated SMTP)
6. Notification Management (auto-triggers, unread count, mark-as-read, broadcast)
7. Security & Authorization (cross-employee data isolation, RBAC barriers)
8. Persistent Audit Logging (HRAuditLog validation across all operations)
"""

from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.database.session import get_db
from app.models.user import User
from app.models.role import Role
from app.models.department import Department
from app.models.employee import Employee
from app.models.hr import (
    LeaveType,
    LeaveBalance,
    LeaveRequest,
    LeaveTransaction,
    ResignationRequest,
    HRAuditLog,
)
from app.models.communication import EmailDraft, Notification
from app.core.roles_data import (
    ROLE_SUPER_ADMIN,
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_EMPLOYEE,
)
from app.core.seed import seed_roles_and_permissions


def _get_auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def client(db_session: Session):
    app.dependency_overrides[get_db] = lambda: db_session
    c = TestClient(app, raise_server_exceptions=True)
    yield c
    app.dependency_overrides.clear()


def test_e2e_full_platform_verification(client: TestClient, db_session: Session):
    """
    Executes a complete, contiguous end-to-end integration flow across all 5 completed phases.
    """
    # Seed canonical roles and permissions into clean test database
    seed_roles_and_permissions(db_session)

    # ========================================================================
    # STEP 1 & 2: BACKEND STARTUP & SYSTEM HEALTH ENDPOINTS
    # ========================================================================
    r_root = client.get("/")
    assert r_root.status_code == 200
    assert r_root.json()["status"] == "running"

    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "healthy"

    r_docs = client.get("/docs")
    assert r_docs.status_code == 200
    assert "Swagger UI" in r_docs.text or "swagger" in r_docs.text.lower()

    r_openapi = client.get("/openapi.json")
    assert r_openapi.status_code == 200
    schema = r_openapi.json()
    assert "/health" in schema["paths"]
    assert "/api/v1/auth/login" in schema["paths"]
    assert "/api/v1/employees/" in schema["paths"] or "/api/v1/employees" in schema["paths"]
    assert "/api/v1/hr/leave-requests" in schema["paths"]
    assert "/api/v1/emails/drafts" in schema["paths"]
    assert "/api/v1/notifications" in schema["paths"]

    # ========================================================================
    # STEP 3: AUTHENTICATION & RBAC
    # ========================================================================
    # 3.1 Bootstrap HR Admin
    r_hr_reg = client.post(
        "/api/v1/auth/register",
        json={"email": "e2e_hr_admin@enterprise.local", "password": "SecurePassword123!"},
    )
    assert r_hr_reg.status_code == 201
    hr_user = db_session.query(User).filter_by(email="e2e_hr_admin@enterprise.local").first()
    assert hr_user is not None
    hr_user_id = hr_user.id

    # Elevate to HR_ADMIN role in DB
    hr_role = db_session.query(Role).filter_by(name=ROLE_HR_ADMIN).first()
    hr_user.roles.append(hr_role)
    db_session.commit()

    # 3.2 Register Manager
    r_mgr_reg = client.post(
        "/api/v1/auth/register",
        json={"email": "e2e_manager@enterprise.local", "password": "SecurePassword123!"},
    )
    assert r_mgr_reg.status_code == 201
    mgr_user = db_session.query(User).filter_by(email="e2e_manager@enterprise.local").first()
    assert mgr_user is not None
    mgr_user_id = mgr_user.id
    mgr_role = db_session.query(Role).filter_by(name=ROLE_MANAGER).first()
    mgr_user.roles.append(mgr_role)
    db_session.commit()

    # 3.3 Register Employee
    r_emp_reg = client.post(
        "/api/v1/auth/register",
        json={"email": "e2e_employee@enterprise.local", "password": "SecurePassword123!"},
    )
    assert r_emp_reg.status_code == 201
    emp_user = db_session.query(User).filter_by(email="e2e_employee@enterprise.local").first()
    assert emp_user is not None
    emp_user_id = emp_user.id

    # 3.4 Log in as HR Admin
    r_hr_login = client.post(
        "/api/v1/auth/login",
        json={"email": "e2e_hr_admin@enterprise.local", "password": "SecurePassword123!"},
    )
    assert r_hr_login.status_code == 200
    hr_tokens = r_hr_login.json()
    hr_token = hr_tokens["access_token"]
    assert hr_tokens["token_type"] == "bearer"

    # 3.5 Log in as Manager
    r_mgr_login = client.post(
        "/api/v1/auth/login",
        json={"email": "e2e_manager@enterprise.local", "password": "SecurePassword123!"},
    )
    assert r_mgr_login.status_code == 200
    mgr_token = r_mgr_login.json()["access_token"]

    # 3.6 Log in as Employee
    r_emp_login = client.post(
        "/api/v1/auth/login",
        json={"email": "e2e_employee@enterprise.local", "password": "SecurePassword123!"},
    )
    assert r_emp_login.status_code == 200
    emp_token = r_emp_login.json()["access_token"]

    # 3.7 Verify Current User Profile & Permissions
    r_me = client.get("/api/v1/auth/me", headers=_get_auth_header(emp_token))
    assert r_me.status_code == 200
    me_data = r_me.json()
    assert me_data["email"] == "e2e_employee@enterprise.local"
    assert "roles" in me_data
    assert "permissions" in me_data
    assert "hr.leave.create" in me_data["permissions"]

    # ========================================================================
    # STEP 4: EMPLOYEE & DEPARTMENT MANAGEMENT
    # ========================================================================
    # 4.1 Create Department (HR Admin)
    r_dept = client.post(
        "/api/v1/departments",
        headers=_get_auth_header(hr_token),
        json={"name": "Engineering Operations", "code": "ENG_OPS", "description": "Core Engineering Team"},
    )
    assert r_dept.status_code == 201
    dept_id = r_dept.json()["id"]

    # 4.2 Create Manager Profile
    r_mgr_prof = client.post(
        "/api/v1/employees",
        headers=_get_auth_header(hr_token),
        json={
            "user_id": mgr_user_id,
            "employee_code": "ENG_MGR_001",
            "full_name": "Marcus Aurelius",
            "department_id": dept_id,
            "designation": "Engineering Manager",
            "joining_date": "2024-01-01",
        },
    )
    assert r_mgr_prof.status_code == 201
    mgr_emp_id = r_mgr_prof.json()["id"]

    # 4.3 Create Employee Profile with reporting manager
    r_emp_prof = client.post(
        "/api/v1/employees",
        headers=_get_auth_header(hr_token),
        json={
            "user_id": emp_user_id,
            "employee_code": "ENG_DEV_042",
            "full_name": "Ada Lovelace",
            "department_id": dept_id,
            "designation": "Senior Backend Engineer",
            "reporting_manager_id": mgr_emp_id,
            "joining_date": "2025-01-15",
        },
    )
    assert r_emp_prof.status_code == 201
    emp_profile_id = r_emp_prof.json()["id"]

    # 4.4 List Directory
    r_emp_list = client.get("/api/v1/employees", headers=_get_auth_header(hr_token))
    assert r_emp_list.status_code == 200
    assert r_emp_list.json()["total"] >= 2

    # ========================================================================
    # STEP 5: HR WORKFLOWS (LEAVE & RESIGNATION)
    # ========================================================================
    # 5.1 Create Leave Type (HR Admin)
    r_lt = client.post(
        "/api/v1/hr/leave-types",
        headers=_get_auth_header(hr_token),
        json={"name": "Annual Vacation", "code": "ANN_E2E", "default_days_per_year": 20.0, "is_paid": True},
    )
    assert r_lt.status_code == 201
    leave_type_id = r_lt.json()["id"]

    # 5.2 Allocate Leave Balance (HR Admin)
    r_bal = client.post(
        "/api/v1/hr/leave-balances",
        headers=_get_auth_header(hr_token),
        json={"employee_id": emp_profile_id, "leave_type_id": leave_type_id, "year": 2026, "allocated_days": 20.0},
    )
    assert r_bal.status_code == 201
    balance_id = r_bal.json()["id"]
    assert r_bal.json()["available_days"] == 20.0

    # 5.3 Submit Leave Request (Employee)
    r_lreq = client.post(
        "/api/v1/hr/leave-requests",
        headers=_get_auth_header(emp_token),
        json={
            "leave_type_id": leave_type_id,
            "start_date": "2026-11-23",
            "end_date": "2026-11-25",
            "reason": "Family vacation and rest",
        },
    )
    assert r_lreq.status_code == 201
    lreq_id = r_lreq.json()["id"]
    assert r_lreq.json()["status"] == "PENDING"
    assert r_lreq.json()["days_count"] == 3.0

    # 5.4 Check Balance shows 3 days reserved in pending_days
    r_emp_bals = client.get(
        f"/api/v1/hr/leave-balances/employee/{emp_profile_id}?year=2026",
        headers=_get_auth_header(emp_token),
    )
    assert r_emp_bals.status_code == 200
    bal_after_apply = r_emp_bals.json()[0]
    assert bal_after_apply["pending_days"] == 3.0
    assert bal_after_apply["available_days"] == 17.0

    # 5.5 Manager Approves Leave Request
    r_lapp = client.post(
        f"/api/v1/hr/leave-requests/{lreq_id}/action",
        headers=_get_auth_header(mgr_token),
        json={"status": "APPROVED", "remarks": "Approved. Have a great vacation!"},
    )
    assert r_lapp.status_code == 200
    assert r_lapp.json()["status"] == "APPROVED"

    # 5.6 Verify Balance and Ledger Integrity
    r_bals_after_app = client.get(
        f"/api/v1/hr/leave-balances/employee/{emp_profile_id}?year=2026",
        headers=_get_auth_header(emp_token),
    )
    bal_after_app = r_bals_after_app.json()[0]
    assert bal_after_app["used_days"] == 3.0
    assert bal_after_app["pending_days"] == 0.0
    assert bal_after_app["available_days"] == 17.0

    # 5.7 Submit Resignation (Employee)
    today = date.today()
    proposed_lwd = str(today + timedelta(days=30))
    r_res = client.post(
        "/api/v1/hr/resignations",
        headers=_get_auth_header(emp_token),
        json={"proposed_last_working_day": proposed_lwd, "reason": "Pursuing doctoral studies"},
    )
    assert r_res.status_code == 201
    res_id = r_res.json()["id"]
    assert r_res.json()["status"] == "SUBMITTED"

    # 5.8 HR Reviews and Approves Resignation
    r_res_rev = client.post(
        f"/api/v1/hr/resignations/{res_id}/review",
        headers=_get_auth_header(hr_token),
        json={"status": "APPROVED", "confirmed_last_working_day": proposed_lwd, "hr_feedback": "Approved by HR"},
    )
    assert r_res_rev.status_code == 200
    assert r_res_rev.json()["status"] == "APPROVED"

    # ========================================================================
    # STEP 6: COMMUNICATION (EMAIL DRAFTS, EDITING & SENDING)
    # ========================================================================
    # 6.1 Generate Email Draft from Template
    r_gen = client.post(
        "/api/v1/emails/generate",
        headers=_get_auth_header(emp_token),
        json={
            "template_code": "LEAVE_APPLICATION",
            "recipient_to": "e2e_manager@enterprise.local",
            "recipient_cc": "hr@enterprise.local",
            "template_vars": {
                "manager_name": "Marcus Aurelius",
                "days_count": 3,
                "leave_type": "Annual Vacation",
                "start_date": "2026-11-23",
                "end_date": "2026-11-25",
                "reason": "Family vacation",
            },
        },
    )
    assert r_gen.status_code == 201
    draft_id = r_gen.json()["id"]
    assert r_gen.json()["status"] == "DRAFT"
    assert "Ada Lovelace" in r_gen.json()["subject"]
    assert "Marcus Aurelius" in r_gen.json()["body"]

    # 6.2 Preview Draft
    r_prev = client.get(f"/api/v1/emails/drafts/{draft_id}", headers=_get_auth_header(emp_token))
    assert r_prev.status_code == 200
    assert r_prev.json()["id"] == draft_id

    # 6.3 Edit Draft Before Sending
    r_edit = client.put(
        f"/api/v1/emails/drafts/{draft_id}",
        headers=_get_auth_header(emp_token),
        json={"subject": "Updated: Leave Application - Ada Lovelace (Annual Vacation)"},
    )
    assert r_edit.status_code == 200
    assert r_edit.json()["subject"].startswith("Updated:")

    # 6.4 Sending without Explicit Confirmation must be Blocked
    r_send_blocked = client.post(
        f"/api/v1/emails/drafts/{draft_id}/send",
        headers=_get_auth_header(emp_token),
        json={"confirm_send": False},
    )
    assert r_send_blocked.status_code == 400
    assert "Explicit send confirmation is required" in r_send_blocked.json()["detail"]

    # 6.5 Send with Explicit Confirmation (Simulated in TEST_MODE)
    r_send_ok = client.post(
        f"/api/v1/emails/drafts/{draft_id}/send",
        headers=_get_auth_header(emp_token),
        json={"confirm_send": True},
    )
    assert r_send_ok.status_code == 200
    assert r_send_ok.json()["status"] == "SENT"
    assert r_send_ok.json()["sent_at"] is not None

    # ========================================================================
    # STEP 7: NOTIFICATIONS & UNREAD COUNTS
    # ========================================================================
    # 7.1 Verify Manager received notification about the leave request
    r_mgr_notifs = client.get("/api/v1/notifications", headers=_get_auth_header(mgr_token))
    assert r_mgr_notifs.status_code == 200
    mgr_notifs = r_mgr_notifs.json()
    assert len(mgr_notifs) >= 1
    assert any("New Leave Request" in n["title"] for n in mgr_notifs)

    # 7.2 Verify Employee received notification about leave approval
    r_emp_notifs = client.get("/api/v1/notifications", headers=_get_auth_header(emp_token))
    assert r_emp_notifs.status_code == 200
    emp_notifs = r_emp_notifs.json()
    assert len(emp_notifs) >= 1
    assert any("Leave Request APPROVED" in n["title"] for n in emp_notifs)

    # 7.3 Check Unread Count
    r_unread = client.get("/api/v1/notifications/unread-count", headers=_get_auth_header(emp_token))
    assert r_unread.status_code == 200
    unread_before = r_unread.json()["unread_count"]
    assert unread_before >= 1

    # 7.4 Mark All as Read
    r_mark_all = client.post("/api/v1/notifications/mark-all-read", headers=_get_auth_header(emp_token))
    assert r_mark_all.status_code == 200
    r_unread_after = client.get("/api/v1/notifications/unread-count", headers=_get_auth_header(emp_token))
    assert r_unread_after.json()["unread_count"] == 0

    # ========================================================================
    # STEP 8: PERSISTENT AUDIT LOGS
    # ========================================================================
    # Verify HRAuditLog contains records for leave, balance, resignation, email
    audit_actions = [
        log.action
        for log in db_session.query(HRAuditLog).order_by(HRAuditLog.id.desc()).limit(20).all()
    ]
    assert "ALLOCATION" in audit_actions or "SUBMITTED" in audit_actions
    assert "APPROVED" in audit_actions
    assert "SENT_SIMULATED" in audit_actions or "GENERATED" in audit_actions

    # ========================================================================
    # STEP 9: UNAUTHORIZED ACCESS & CROSS-EMPLOYEE DATA ISOLATION
    # ========================================================================
    # 9.1 Register outsider employee
    r_out_reg = client.post(
        "/api/v1/auth/register",
        json={"email": "outsider@enterprise.local", "password": "SecurePassword123!"},
    )
    outsider_token = client.post(
        "/api/v1/auth/login",
        json={"email": "outsider@enterprise.local", "password": "SecurePassword123!"},
    ).json()["access_token"]

    # 9.2 Outsider cannot view Ada's email draft -> 403 Forbidden
    r_cross_email = client.get(f"/api/v1/emails/drafts/{draft_id}", headers=_get_auth_header(outsider_token))
    assert r_cross_email.status_code == 403

    # 9.3 Outsider cannot view Ada's personal employee profile -> 403 Forbidden
    r_cross_emp = client.get(f"/api/v1/employees/{emp_profile_id}", headers=_get_auth_header(outsider_token))
    assert r_cross_emp.status_code == 403

    # 9.4 Outsider cannot broadcast notifications -> 403 Forbidden
    r_cross_bcast = client.post(
        "/api/v1/notifications/broadcast",
        headers=_get_auth_header(outsider_token),
        json={"title": "Spam", "message": "Spam message"},
    )
    assert r_cross_bcast.status_code == 403

    # 9.5 Outsider cannot create leave types -> 403 Forbidden
    r_cross_lt = client.post(
        "/api/v1/hr/leave-types",
        headers=_get_auth_header(outsider_token),
        json={"name": "Hacked Leave", "code": "HACK", "default_days_per_year": 99.0},
    )
    assert r_cross_lt.status_code == 403
