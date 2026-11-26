from datetime import date
import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.seed import seed_roles_and_permissions
from app.core.roles_data import (
    ROLE_SUPER_ADMIN,
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_EMPLOYEE,
    ROLE_FINANCE,
    ROLE_IT_SUPPORT,
)
from app.models.user import User
from app.models.role import Role
from app.models.department import Department
from app.models.employee import Employee
from app.schemas.department import (
    DepartmentCreate,
    DepartmentUpdate,
    DepartmentStatusUpdate,
)
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeUpdate,
    EmployeeStatusUpdate,
)
from app.services.department_service import department_service
from app.services.employee_service import employee_service
from app.api.v1.departments import (
    create_department,
    list_departments,
    get_department,
    update_department,
    update_department_status,
    get_department_employees,
)
from app.api.v1.employees import (
    create_employee,
    list_employees,
    get_my_employee_profile,
    get_employee,
    update_employee,
    update_employee_status,
)
from app.api.deps import require_roles, get_current_active_user


# Helper to provision a user with a given role
def _create_user_with_role(db: Session, email: str, role_name: str, is_active: bool = True) -> User:
    seed_roles_and_permissions(db)
    user = User(email=email, hashed_password="$argon2id$v=19$mockhash", is_active=is_active)
    role = db.query(Role).filter(Role.name == role_name).first()
    if role:
        user.roles.append(role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# ==========================================
# 1. DEPARTMENT MANAGEMENT TESTS
# ==========================================

def test_department_creation_success(db_session: Session):
    """Test successful department creation by HR_ADMIN."""
    hr_user = _create_user_with_role(db_session, "hr_dept_create@corp.com", ROLE_HR_ADMIN)
    req = DepartmentCreate(
        name="Platform Engineering",
        code="PLAT",
        description="Core Infrastructure & Cloud Platform",
        is_active=True,
    )
    dept = create_department(data=req, db=db_session, current_user=hr_user)
    assert dept.id is not None
    assert dept.name == "Platform Engineering"
    assert dept.code == "PLAT"
    assert dept.is_active is True
    assert dept.created_at is not None


def test_department_duplicate_name_rejected(db_session: Session):
    """Test rejection of duplicate department name."""
    hr_user = _create_user_with_role(db_session, "hr_dept_dup_name@corp.com", ROLE_HR_ADMIN)
    req1 = DepartmentCreate(name="Operations", code="OPS-1")
    create_department(data=req1, db=db_session, current_user=hr_user)

    req2 = DepartmentCreate(name="Operations", code="OPS-2")
    with pytest.raises(HTTPException) as exc_info:
        create_department(data=req2, db=db_session, current_user=hr_user)
    assert exc_info.value.status_code == 400
    assert "already exists" in exc_info.value.detail


def test_department_duplicate_code_rejected(db_session: Session):
    """Test rejection of duplicate department code."""
    hr_user = _create_user_with_role(db_session, "hr_dept_dup_code@corp.com", ROLE_HR_ADMIN)
    req1 = DepartmentCreate(name="Human Resources", code="HR-CORP")
    create_department(data=req1, db=db_session, current_user=hr_user)

    req2 = DepartmentCreate(name="People Operations", code="HR-CORP")
    with pytest.raises(HTTPException) as exc_info:
        create_department(data=req2, db=db_session, current_user=hr_user)
    assert exc_info.value.status_code == 400
    assert "already exists" in exc_info.value.detail


def test_department_invalid_head_rejection(db_session: Session):
    """Test rejection of non-existent or inactive department head."""
    hr_user = _create_user_with_role(db_session, "hr_invalid_head@corp.com", ROLE_HR_ADMIN)
    req = DepartmentCreate(name="Security", code="SEC", head_id=999999)
    with pytest.raises(HTTPException) as exc_info:
        create_department(data=req, db=db_session, current_user=hr_user)
    assert exc_info.value.status_code == 404
    assert "does not exist" in exc_info.value.detail


def test_department_listing_and_filtering(db_session: Session):
    """Test listing departments with active/inactive filtering."""
    hr_user = _create_user_with_role(db_session, "hr_dept_list@corp.com", ROLE_HR_ADMIN)
    d1 = Department(name="Dept Active", code="D-ACT", is_active=True)
    d2 = Department(name="Dept Inactive", code="D-INACT", is_active=False)
    db_session.add_all([d1, d2])
    db_session.commit()

    all_depts = list_departments(skip=0, limit=10, is_active=None, db=db_session, current_user=hr_user)
    assert any(d.code == "D-ACT" for d in all_depts)
    assert any(d.code == "D-INACT" for d in all_depts)

    active_only = list_departments(skip=0, limit=10, is_active=True, db=db_session, current_user=hr_user)
    assert any(d.code == "D-ACT" for d in active_only)
    assert not any(d.code == "D-INACT" for d in active_only)


def test_department_update_success_and_duplicate_prevention(db_session: Session):
    """Test department update and conflict prevention."""
    hr_user = _create_user_with_role(db_session, "hr_dept_update@corp.com", ROLE_HR_ADMIN)
    d1 = Department(name="Sales", code="SLS", is_active=True)
    d2 = Department(name="Marketing", code="MKT", is_active=True)
    db_session.add_all([d1, d2])
    db_session.commit()

    # Update description successfully
    updated = update_department(
        department_id=d1.id,
        data=DepartmentUpdate(description="Global Enterprise Sales"),
        db=db_session,
        current_user=hr_user,
    )
    assert updated.description == "Global Enterprise Sales"

    # Attempting to update d1 name to d2 name must fail
    with pytest.raises(HTTPException) as exc_info:
        update_department(
            department_id=d1.id,
            data=DepartmentUpdate(name="Marketing"),
            db=db_session,
            current_user=hr_user,
        )
    assert exc_info.value.status_code == 400


def test_prevent_unsafe_department_deactivation(db_session: Session):
    """Test that deactivating a department with active assigned employees is blocked."""
    hr_user = _create_user_with_role(db_session, "hr_dept_unsafe@corp.com", ROLE_HR_ADMIN)
    dept = Department(name="Customer Support", code="CS", is_active=True)
    emp_user = _create_user_with_role(db_session, "cs_rep@corp.com", ROLE_EMPLOYEE)
    db_session.add(dept)
    db_session.commit()

    # Assign an active employee to this department
    emp = Employee(
        employee_code="EMP-CS-01",
        user_id=emp_user.id,
        full_name="Support Specialist",
        department_id=dept.id,
        employment_status="ACTIVE",
    )
    db_session.add(emp)
    db_session.commit()

    # Deactivation attempt must fail with HTTP 400
    with pytest.raises(HTTPException) as exc_info:
        update_department_status(
            department_id=dept.id,
            data=DepartmentStatusUpdate(is_active=False),
            db=db_session,
            current_user=hr_user,
        )
    assert exc_info.value.status_code == 400
    assert "Cannot deactivate department" in exc_info.value.detail
    assert "active assigned employee" in exc_info.value.detail

    # Reassign or deactivate employee first, then department deactivation succeeds
    emp.employment_status = "INACTIVE"
    db_session.commit()

    deactivated = update_department_status(
        department_id=dept.id,
        data=DepartmentStatusUpdate(is_active=False),
        db=db_session,
        current_user=hr_user,
    )
    assert deactivated.is_active is False


# ==========================================
# 2. EMPLOYEE MANAGEMENT TESTS
# ==========================================

def test_employee_creation_success(db_session: Session):
    """Test successful employee creation by HR Admin."""
    hr_user = _create_user_with_role(db_session, "hr_emp_create@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user_with_role(db_session, "target_hire@corp.com", ROLE_EMPLOYEE)
    dept = Department(name="Engineering Dept", code="ENG-DEPT", is_active=True)
    db_session.add(dept)
    db_session.commit()

    req = EmployeeCreate(
        employee_code="EMP-1001",
        user_id=emp_user.id,
        first_name="Jane",
        last_name="Doe",
        department_id=dept.id,
        designation="Principal Architect",
        employment_type="FULL_TIME",
        joining_date=date(2025, 1, 10),
        employment_status="ACTIVE",
    )
    emp = create_employee(data=req, db=db_session, current_user=hr_user)

    assert emp.id is not None
    assert emp.employee_code == "EMP-1001"
    assert emp.full_name == "Jane Doe"
    assert emp.work_email == "target_hire@corp.com"
    assert emp.department.code == "ENG-DEPT"


def test_employee_duplicate_code_rejected(db_session: Session):
    """Test duplicate employee code rejection."""
    hr_user = _create_user_with_role(db_session, "hr_dup_emp_code@corp.com", ROLE_HR_ADMIN)
    u1 = _create_user_with_role(db_session, "dup_code_u1@corp.com", ROLE_EMPLOYEE)
    u2 = _create_user_with_role(db_session, "dup_code_u2@corp.com", ROLE_EMPLOYEE)

    req1 = EmployeeCreate(employee_code="EMP-DUP", user_id=u1.id, full_name="User One")
    create_employee(data=req1, db=db_session, current_user=hr_user)

    req2 = EmployeeCreate(employee_code="EMP-DUP", user_id=u2.id, full_name="User Two")
    with pytest.raises(HTTPException) as exc_info:
        create_employee(data=req2, db=db_session, current_user=hr_user)
    assert exc_info.value.status_code == 400
    assert "already assigned" in exc_info.value.detail


def test_employee_user_already_linked_rejected(db_session: Session):
    """Test that a user cannot have multiple employee records (1:1 constraint)."""
    hr_user = _create_user_with_role(db_session, "hr_dup_link@corp.com", ROLE_HR_ADMIN)
    u1 = _create_user_with_role(db_session, "dup_link_u1@corp.com", ROLE_EMPLOYEE)

    req1 = EmployeeCreate(employee_code="EMP-LINK-1", user_id=u1.id, full_name="User One")
    create_employee(data=req1, db=db_session, current_user=hr_user)

    req2 = EmployeeCreate(employee_code="EMP-LINK-2", user_id=u1.id, full_name="User One Duplicate")
    with pytest.raises(HTTPException) as exc_info:
        create_employee(data=req2, db=db_session, current_user=hr_user)
    assert exc_info.value.status_code == 400
    assert "already has an associated employee profile" in exc_info.value.detail


def test_employee_invalid_department_rejected(db_session: Session):
    """Test rejection when assigning to an invalid or inactive department."""
    hr_user = _create_user_with_role(db_session, "hr_invalid_dept@corp.com", ROLE_HR_ADMIN)
    u1 = _create_user_with_role(db_session, "inv_dept_u1@corp.com", ROLE_EMPLOYEE)

    # Non-existent department
    req = EmployeeCreate(employee_code="EMP-INV-DEPT", user_id=u1.id, department_id=999999)
    with pytest.raises(HTTPException) as exc_info:
        create_employee(data=req, db=db_session, current_user=hr_user)
    assert exc_info.value.status_code == 404

    # Inactive department
    inactive_dept = Department(name="Closed Branch", code="CLSD", is_active=False)
    db_session.add(inactive_dept)
    db_session.commit()

    req_inactive = EmployeeCreate(employee_code="EMP-INACT-DEPT", user_id=u1.id, department_id=inactive_dept.id)
    with pytest.raises(HTTPException) as exc_info:
        create_employee(data=req_inactive, db=db_session, current_user=hr_user)
    assert exc_info.value.status_code == 400
    assert "inactive department" in exc_info.value.detail


def test_employee_invalid_reporting_manager_rejected(db_session: Session):
    """Test rejection of invalid or inactive reporting manager."""
    hr_user = _create_user_with_role(db_session, "hr_inv_mgr@corp.com", ROLE_HR_ADMIN)
    u1 = _create_user_with_role(db_session, "inv_mgr_u1@corp.com", ROLE_EMPLOYEE)

    # Non-existent manager
    req = EmployeeCreate(employee_code="EMP-INV-MGR", user_id=u1.id, reporting_manager_id=999999)
    with pytest.raises(HTTPException) as exc_info:
        create_employee(data=req, db=db_session, current_user=hr_user)
    assert exc_info.value.status_code == 404


def test_employee_listing_pagination_and_search(db_session: Session):
    """Test pagination, name search, code search, and department filter."""
    admin_user = _create_user_with_role(db_session, "admin_search@corp.com", ROLE_SUPER_ADMIN)
    dept = Department(name="AI Lab", code="AILAB", is_active=True)
    db_session.add(dept)
    db_session.commit()

    # Create 3 employees
    for i in range(1, 4):
        u = _create_user_with_role(db_session, f"scientist_{i}@corp.com", ROLE_EMPLOYEE)
        emp = Employee(
            employee_code=f"EMP-SCI-{i:03d}",
            user_id=u.id,
            first_name=f"Scientist{i}",
            last_name="Alpha",
            full_name=f"Scientist{i} Alpha",
            work_email=f"scientist_{i}@corp.com",
            department_id=dept.id,
            designation="AI Researcher",
            employment_status="ACTIVE",
        )
        db_session.add(emp)
    db_session.commit()

    # Test pagination
    res_page = list_employees(skip=0, limit=2, db=db_session, current_user=admin_user)
    assert len(res_page.items) == 2
    assert res_page.total >= 3

    # Test search by code
    res_search_code = list_employees(search="EMP-SCI-002", db=db_session, current_user=admin_user)
    assert len(res_search_code.items) == 1
    assert res_search_code.items[0].employee_code == "EMP-SCI-002"

    # Test search by email
    res_search_email = list_employees(search="scientist_3@corp.com", db=db_session, current_user=admin_user)
    assert len(res_search_email.items) == 1
    assert res_search_email.items[0].employee_code == "EMP-SCI-003"


def test_employee_self_profile_access(db_session: Session):
    """Test that an employee can access their own profile via GET /me."""
    u = _create_user_with_role(db_session, "self_emp@corp.com", ROLE_EMPLOYEE)
    emp = Employee(
        employee_code="EMP-SELF-01",
        user_id=u.id,
        full_name="Self Access Employee",
        employment_status="ACTIVE",
    )
    db_session.add(emp)
    db_session.commit()

    my_profile = get_my_employee_profile(db=db_session, current_user=u)
    assert my_profile.id == emp.id
    assert my_profile.employee_code == "EMP-SELF-01"


def test_employee_deactivation_soft_delete(db_session: Session):
    """Test employee deactivation preserves historical records."""
    hr_user = _create_user_with_role(db_session, "hr_deactivate@corp.com", ROLE_HR_ADMIN)
    u = _create_user_with_role(db_session, "departing_emp@corp.com", ROLE_EMPLOYEE)
    emp = Employee(
        employee_code="EMP-DEACT-01",
        user_id=u.id,
        full_name="Departing Employee",
        employment_status="ACTIVE",
    )
    db_session.add(emp)
    db_session.commit()

    # Deactivate
    updated = update_employee_status(
        employee_id=emp.id,
        data=EmployeeStatusUpdate(employment_status="INACTIVE"),
        db=db_session,
        current_user=hr_user,
    )
    assert updated.employment_status == "INACTIVE"

    # Historical record still exists in DB
    refetched = db_session.get(Employee, emp.id)
    assert refetched is not None
    assert refetched.employment_status == "INACTIVE"


# ==========================================
# 3. SECURITY & ROW-LEVEL RBAC TESTS
# ==========================================

def test_employee_cannot_access_another_employee_profile(db_session: Session):
    """IDOR Test: An employee cannot access another employee's private profile by ID."""
    u1 = _create_user_with_role(db_session, "alice_emp@corp.com", ROLE_EMPLOYEE)
    e1 = Employee(employee_code="EMP-ALICE", user_id=u1.id, full_name="Alice Adams")

    u2 = _create_user_with_role(db_session, "bob_emp@corp.com", ROLE_EMPLOYEE)
    e2 = Employee(employee_code="EMP-BOB", user_id=u2.id, full_name="Bob Brown")

    db_session.add_all([e1, e2])
    db_session.commit()

    # Alice accessing her own profile -> ALLOWED
    self_view = get_employee(employee_id=e1.id, db=db_session, current_user=u1)
    assert self_view.id == e1.id

    # Alice attempting to access Bob's profile -> FORBIDDEN (HTTP 403)
    with pytest.raises(HTTPException) as exc_info:
        get_employee(employee_id=e2.id, db=db_session, current_user=u1)
    assert exc_info.value.status_code == 403
    assert "Cannot access other employee profiles" in exc_info.value.detail


def test_manager_cannot_access_unrelated_employees(db_session: Session):
    """Row-Level Security: Manager can access subordinate profiles but NOT unrelated employees."""
    mgr_user = _create_user_with_role(db_session, "mgr_finance@corp.com", ROLE_MANAGER)
    mgr_emp = Employee(employee_code="EMP-MGR-01", user_id=mgr_user.id, full_name="Finance Manager")
    db_session.add(mgr_emp)
    db_session.commit()

    # Direct subordinate
    sub_user = _create_user_with_role(db_session, "sub_analyst@corp.com", ROLE_EMPLOYEE)
    sub_emp = Employee(
        employee_code="EMP-SUB-01",
        user_id=sub_user.id,
        full_name="Financial Analyst",
        reporting_manager_id=mgr_emp.id,
    )

    # Unrelated employee
    other_user = _create_user_with_role(db_session, "other_engineer@corp.com", ROLE_EMPLOYEE)
    other_emp = Employee(
        employee_code="EMP-ENG-OTHER",
        user_id=other_user.id,
        full_name="Other Department Engineer",
    )
    db_session.add_all([sub_emp, other_emp])
    db_session.commit()

    # Manager accessing subordinate -> ALLOWED
    sub_view = get_employee(employee_id=sub_emp.id, db=db_session, current_user=mgr_user)
    assert sub_view.id == sub_emp.id

    # Manager accessing unrelated employee -> FORBIDDEN (HTTP 403)
    with pytest.raises(HTTPException) as exc_info:
        get_employee(employee_id=other_emp.id, db=db_session, current_user=mgr_user)
    assert exc_info.value.status_code == 403
    assert "Manager can only access subordinate employee profiles" in exc_info.value.detail


def test_employee_cannot_modify_restricted_fields(db_session: Session):
    """Privilege Escalation Test: Employee cannot modify HR-controlled fields."""
    u = _create_user_with_role(db_session, "emp_esc@corp.com", ROLE_EMPLOYEE)
    emp = Employee(
        employee_code="EMP-ESC-01",
        user_id=u.id,
        full_name="Junior Dev",
        designation="Junior Developer",
        employment_status="ACTIVE",
    )
    db_session.add(emp)
    db_session.commit()

    # Permitted update: phone / first_name
    update_ok = update_employee(
        employee_id=emp.id,
        data=EmployeeUpdate(phone="+1-555-0199"),
        db=db_session,
        current_user=u,
    )
    assert update_ok.phone == "+1-555-0199"

    # Restricted field update: attempting to promote self to VP / Director
    with pytest.raises(HTTPException) as exc_info:
        update_employee(
            employee_id=emp.id,
            data=EmployeeUpdate(designation="Vice President of Engineering"),
            db=db_session,
            current_user=u,
        )
    assert exc_info.value.status_code == 403
    assert "cannot be modified by employees" in exc_info.value.detail

    # Restricted field update: attempting to change employment status
    with pytest.raises(HTTPException) as exc_info2:
        update_employee(
            employee_id=emp.id,
            data=EmployeeUpdate(employment_status="TERMINATED"),
            db=db_session,
            current_user=u,
        )
    assert exc_info2.value.status_code == 403


def test_manager_cannot_modify_other_employees(db_session: Session):
    """Authorization Test: Manager cannot update HR fields on other employees."""
    mgr_user = _create_user_with_role(db_session, "mgr_write_test@corp.com", ROLE_MANAGER)
    sub_user = _create_user_with_role(db_session, "sub_write_test@corp.com", ROLE_EMPLOYEE)

    mgr_emp = Employee(employee_code="EMP-MGR-W", user_id=mgr_user.id, full_name="Tech Manager")
    db_session.add(mgr_emp)
    db_session.commit()

    sub_emp = Employee(
        employee_code="EMP-SUB-W",
        user_id=sub_user.id,
        full_name="Software Engineer",
        reporting_manager_id=mgr_emp.id,
    )
    db_session.add(sub_emp)
    db_session.commit()

    # Manager attempting to modify subordinate record must fail with 403
    with pytest.raises(HTTPException) as exc_info:
        update_employee(
            employee_id=sub_emp.id,
            data=EmployeeUpdate(designation="Staff Engineer"),
            db=db_session,
            current_user=mgr_user,
        )
    assert exc_info.value.status_code == 403


def test_inactive_user_access_rejected(db_session: Session):
    """Security Test: Inactive users cannot access endpoints."""
    inactive_user = _create_user_with_role(db_session, "inactive_test@corp.com", ROLE_EMPLOYEE, is_active=False)
    with pytest.raises(HTTPException) as exc_info:
        get_current_active_user(current_user=inactive_user)
    assert exc_info.value.status_code == 403
    assert "Inactive user account" in exc_info.value.detail


def test_unauthorized_role_rejected_for_hr_endpoints(db_session: Session):
    """Security Test: Standard employee cannot invoke HR/Admin endpoints."""
    emp_user = _create_user_with_role(db_session, "emp_role_test@corp.com", ROLE_EMPLOYEE)
    checker = require_roles(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)
    with pytest.raises(HTTPException) as exc_info:
        checker(user=emp_user)
    assert exc_info.value.status_code == 403
    assert "Operation not permitted" in exc_info.value.detail
