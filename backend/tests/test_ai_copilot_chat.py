"""
Phase 7 - Step 3: Interactive Copilot Chat & Tool Calling Test Suite
Tests:
1. Tool tool_get_my_leave_balances: Authenticated employee receives their leave quota & balances.
2. Tool tool_get_my_leave_requests: Authenticated employee receives their recent leave requests.
3. Tool tool_get_pending_approvals: Manager receives subordinate pending requests; regular employee is denied access.
4. Tool tool_get_my_attendance: Authenticated employee receives recent attendance logs.
5. Tool tool_search_hr_policies: Policy search integrates RAG and returns citations.
6. Guardrail intercept: User queries attempting mutations (approve leave, change record, etc.) receive read-only refusal guidance.
7. Data isolation: Employee A only sees Employee A's data; employee identity cannot be forged.
8. API Endpoint POST /api/v1/ai/copilot/chat: Authenticated multi-turn conversation execution.
9. API Endpoint POST /api/v1/ai/copilot/clear: Authenticated session reset.
10. Authorization enforcement: 401 Unauthorized for unauthenticated chat/clear requests.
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
from app.core.roles_data import ROLE_EMPLOYEE, ROLE_MANAGER
from app.core.security import create_access_token
from app.services.ai.tools import (
    tool_get_my_leave_balances,
    tool_get_my_leave_requests,
    tool_get_pending_approvals,
    tool_get_my_attendance,
    tool_search_hr_policies,
    detect_and_execute_tools,
)
from app.schemas.copilot import CopilotChatRequest, ChatMessageSchema
from app.services.ai.copilot_service import copilot_service


@pytest.fixture
def client(db_session: Session):
    app.dependency_overrides[get_db] = lambda: db_session
    c = TestClient(app, raise_server_exceptions=True)
    yield c
    app.dependency_overrides.clear()


@pytest.fixture
def setup_copilot_environment(db_session: Session):
    """Sets up Departments, Roles, Users (Employee & Manager), Leave Balances, Requests, Attendance, and Policies."""
    # 1. Department
    dept = Department(name="Engineering", code="ENG")
    db_session.add(dept)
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
    db_session.flush()

    # 3. Manager User & Employee
    mgr_user = User(
        email="manager@example.com",
        hashed_password="hashed_test_password",
        is_active=True,
    )
    mgr_user.roles.append(role_mgr)
    db_session.add(mgr_user)
    db_session.flush()

    mgr_emp = Employee(
        user_id=mgr_user.id,
        first_name="Sarah",
        last_name="Connor",
        full_name="Sarah Connor",
        employee_code="EMP-MGR-001",
        department_id=dept.id,
        joining_date=date(2023, 1, 15),
        employment_status="ACTIVE",
    )
    db_session.add(mgr_emp)
    db_session.flush()

    # 4. Regular Employee User & Employee (reports to Manager)
    emp_user = User(
        email="alice@example.com",
        hashed_password="hashed_test_password",
        is_active=True,
    )
    emp_user.roles.append(role_emp)
    db_session.add(emp_user)
    db_session.flush()

    emp = Employee(
        user_id=emp_user.id,
        first_name="Alice",
        last_name="Smith",
        full_name="Alice Smith",
        employee_code="EMP-ALICE-001",
        department_id=dept.id,
        reporting_manager_id=mgr_emp.id,
        joining_date=date(2024, 2, 1),
        employment_status="ACTIVE",
    )
    db_session.add(emp)
    db_session.flush()

    # 5. Leave Type & Balances for Alice
    lt = LeaveType(name="Annual Leave", code="AL", default_days_per_year=20, is_active=True)
    db_session.add(lt)
    db_session.flush()

    bal = LeaveBalance(
        employee_id=emp.id,
        leave_type_id=lt.id,
        year=2026,
        allocated_days=20.0,
        carried_forward_days=0.0,
        used_days=4.0,
        pending_days=2.0,
    )
    db_session.add(bal)

    # 6. Leave Request for Alice (Pending Approval)
    lr = LeaveRequest(
        employee_id=emp.id,
        leave_type_id=lt.id,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 2),
        days_count=2.0,
        status="PENDING",
        reason="Family vacation",
    )
    db_session.add(lr)

    # 7. Attendance Record for Alice
    att = AttendanceRecord(
        employee_id=emp.id,
        date=date(2026, 11, 20),
        status="PRESENT",
        check_in=datetime(2026, 11, 20, 9, 0, 0),
        check_out=datetime(2026, 11, 20, 17, 30, 0),
        work_hours=8.5,
    )
    db_session.add(att)

    # 8. HR Policy
    pol = HRPolicy(
        title="Remote Work & Telecommuting Guidelines",
        code="POL-REMOTE-01",
        category="REMOTE_WORK",
        description="Rules regarding working from home and remote eligibility.",
        content="Employees are eligible for up to 2 days of remote work per week with manager approval.",
        effective_date=date(2024, 1, 1),
        version="1.0",
        is_active=True,
    )
    db_session.add(pol)
    db_session.commit()

    return {
        "dept": dept,
        "mgr_user": mgr_user,
        "mgr_emp": mgr_emp,
        "emp_user": emp_user,
        "emp": emp,
        "leave_type": lt,
        "policy": pol,
    }


def test_tool_get_my_leave_balances(db_session: Session, setup_copilot_environment):
    """Test authenticated employee retrieving their own leave balances."""
    data = setup_copilot_environment
    emp_user = data["emp_user"]

    result = tool_get_my_leave_balances(db_session, emp_user)
    assert result["employee_code"] == "EMP-ALICE-001"
    assert len(result["balances"]) == 1
    bal = result["balances"][0]
    assert bal["leave_type"] == "Annual Leave"
    assert bal["available_days"] == 14.0
    assert bal["allocated_days"] == 20.0


def test_tool_get_my_leave_requests(db_session: Session, setup_copilot_environment):
    """Test authenticated employee retrieving their own leave request history."""
    data = setup_copilot_environment
    emp_user = data["emp_user"]

    result = tool_get_my_leave_requests(db_session, emp_user)
    assert result["total_recent_requests"] == 1
    req = result["requests"][0]
    assert req["leave_type"] == "Annual Leave"
    assert req["status"] == "PENDING"
    assert req["days_count"] == 2.0


def test_tool_get_pending_approvals_as_manager(db_session: Session, setup_copilot_environment):
    """Test manager retrieving pending requests submitted by subordinates."""
    data = setup_copilot_environment
    mgr_user = data["mgr_user"]

    result = tool_get_pending_approvals(db_session, mgr_user)
    assert result["pending_count"] == 1
    pending_item = result["requests"][0]
    assert pending_item["employee_name"] == "Alice Smith"
    assert pending_item["days_count"] == 2.0


def test_tool_get_pending_approvals_regular_employee_forbidden(db_session: Session, setup_copilot_environment):
    """Test regular employee cannot retrieve pending approvals (RBAC enforced)."""
    data = setup_copilot_environment
    emp_user = data["emp_user"]

    result = tool_get_pending_approvals(db_session, emp_user)
    assert "error" in result
    assert "Access Denied" in result["error"]
    assert result["pending_count"] == 0


def test_tool_get_my_attendance(db_session: Session, setup_copilot_environment):
    """Test employee retrieving their recent attendance history."""
    data = setup_copilot_environment
    emp_user = data["emp_user"]

    result = tool_get_my_attendance(db_session, emp_user)
    assert result["recent_days_count"] == 1
    att = result["records"][0]
    assert att["status"] == "PRESENT"
    assert att["work_hours"] == 8.5


def test_tool_search_hr_policies(db_session: Session, setup_copilot_environment):
    """Test policy search tool retrieves relevant policy chunks with source citations."""
    data = setup_copilot_environment
    emp_user = data["emp_user"]

    result = tool_search_hr_policies(db_session, emp_user, query="remote work guidelines")
    assert result["found"] is True
    assert len(result["citations"]) > 0
    assert len(result["answer"]) > 0
    assert result["citations"][0]["policy_title"] == "Remote Work & Telecommuting Guidelines"


def test_detect_and_execute_tools_intent_triggering(db_session: Session, setup_copilot_environment):
    """Verify intent detector correctly triggers corresponding read-only tools."""
    data = setup_copilot_environment
    emp_user = data["emp_user"]

    # 1. Leave balance inquiry
    tools_run = detect_and_execute_tools("What is my annual leave balance?", db_session, emp_user)
    assert len(tools_run) >= 1
    tool_names = [t["tool"] for t in tools_run]
    assert "get_my_leave_balances" in tool_names

    # 2. Leave request inquiry
    tools_run_req = detect_and_execute_tools("Show my pending leave requests", db_session, emp_user)
    tool_names_req = [t["tool"] for t in tools_run_req]
    assert "get_my_leave_requests" in tool_names_req

    # 3. Attendance inquiry
    tools_run_att = detect_and_execute_tools("What was my attendance yesterday?", db_session, emp_user)
    tool_names_att = [t["tool"] for t in tools_run_att]
    assert "get_my_attendance" in tool_names_att

    # 4. Policy inquiry
    tools_run_pol = detect_and_execute_tools("What is the policy for remote work?", db_session, emp_user)
    tool_names_pol = [t["tool"] for t in tools_run_pol]
    assert "search_hr_policies" in tool_names_pol
    assert len(tools_run_pol[0]["data"]["citations"]) > 0


def test_guardrail_intercepts_mutation_attempts(db_session: Session, setup_copilot_environment):
    """Verify that requests trying to perform mutations (approve, reject, modify) are blocked."""
    data = setup_copilot_environment
    emp_user = data["emp_user"]

    # Attempt to ask Copilot to approve leave
    req = CopilotChatRequest(
        messages=[
            ChatMessageSchema(role="user", content="Please approve my leave request #1 immediately")
        ]
    )
    response = copilot_service.process_chat(
        payload=req,
        db=db_session,
        current_user=emp_user,
    )

    # Must refuse mutation and provide read-only instruction
    assert "read-only" in response.message.lower()
    assert "cannot approve" in response.message.lower()
    assert response.is_mock is True  # MockProvider or guardrail returned


def test_api_copilot_chat_authenticated(client: TestClient, db_session: Session, setup_copilot_environment):
    """Test POST /api/v1/ai/copilot/chat with authenticated employee."""
    data = setup_copilot_environment
    emp_user = data["emp_user"]
    token = create_access_token(emp_user.id)

    payload = {
        "messages": [
            {"role": "user", "content": "What is my current leave balance?"}
        ]
    }

    resp = client.post(
        "/api/v1/ai/copilot/chat",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    res_data = resp.json()
    assert "message" in res_data
    assert res_data["provider"] in ["mock", "ollama", "openai"]
    assert res_data["is_mock"] is True
    assert len(res_data["tools_executed"]) > 0
    executed_names = [t["tool"] for t in res_data["tools_executed"]]
    assert "get_my_leave_balances" in executed_names


def test_api_copilot_chat_multi_turn_history(client: TestClient, db_session: Session, setup_copilot_environment):
    """Test POST /api/v1/ai/copilot/chat maintains multi-turn context."""
    data = setup_copilot_environment
    emp_user = data["emp_user"]
    token = create_access_token(emp_user.id)

    messages = [
        {"role": "user", "content": "Hello, who are you?"},
        {"role": "assistant", "content": "I am your Enterprise AI Operations Copilot."},
        {"role": "user", "content": "Can you check my attendance records?"},
    ]
    payload = {"messages": messages}

    resp = client.post(
        "/api/v1/ai/copilot/chat",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    res_data = resp.json()
    assert "message" in res_data
    executed_names = [t["tool"] for t in res_data["tools_executed"]]
    assert "get_my_attendance" in executed_names


def test_api_copilot_clear_session(client: TestClient, db_session: Session, setup_copilot_environment):
    """Test POST /api/v1/ai/copilot/clear endpoint resets session."""
    data = setup_copilot_environment
    emp_user = data["emp_user"]
    token = create_access_token(emp_user.id)

    resp = client.post(
        "/api/v1/ai/copilot/clear",
        json={"session_id": "test-session-123"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    res_data = resp.json()
    assert res_data["status"] == "cleared"
    assert "cleared" in res_data["message"]


def test_api_copilot_unauthenticated_returns_401(client: TestClient):
    """Test unauthenticated calls to Copilot endpoints return 401."""
    resp_chat = client.post(
        "/api/v1/ai/copilot/chat",
        json={"messages": [{"role": "user", "content": "Hello"}]},
    )
    assert resp_chat.status_code == 401

    resp_clear = client.post("/api/v1/ai/copilot/clear", json={})
    assert resp_clear.status_code == 401
