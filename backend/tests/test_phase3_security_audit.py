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
from app.schemas.department import DepartmentCreate
from app.schemas.employee import EmployeeCreate, EmployeeUpdate, EmployeeStatusUpdate
from app.api.v1.departments import (
    create_department,
    list_departments,
    get_department,
    get_department_employees,
)
from app.api.v1.employees import (
    create_employee,
    list_employees,
    get_employee,
    get_my_employee_profile,
    update_employee,
    update_employee_status,
)


def _setup_user_with_role(db: Session, email: str, role_name: str, is_active: bool = True) -> User:
    seed_roles_and_permissions(db)
    user = User(email=email, hashed_password="$argon2id$v=19$mockhash", is_active=is_active)
    role = db.query(Role).filter(Role.name == role_name).first()
    if role:
        user.roles.append(role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# ============================================================================
# 1. FINANCE USER DATA ACCESS TESTS
# ============================================================================

def test_finance_user_cannot_access_personal_phone_individual_view(db_session: Session):
    """Security Test: Finance role must NOT receive employee's personal phone number in profile view."""
    hr_user = _setup_user_with_role(db_session, "hr_audit_fin1@corp.com", ROLE_HR_ADMIN)
    fin_user = _setup_user_with_role(db_session, "fin_auditor1@corp.com", ROLE_FINANCE)
    target_user = _setup_user_with_role(db_session, "target_worker1@corp.com", ROLE_EMPLOYEE)

    # Create target employee with phone number
    target_emp = create_employee(
        data=EmployeeCreate(
            employee_code="EMP-FIN-SEC-01",
            user_id=target_user.id,
            first_name="Target",
            last_name="Worker",
            phone="+1-555-PRIVACY-01",
            designation="Senior Accountant",
            employment_type="FULL_TIME",
            joining_date=date(2023, 5, 1),
            employment_status="ACTIVE",
        ),
        db=db_session,
        current_user=hr_user,
    )

    # HR Admin views record -> phone is visible
    hr_view = get_employee(employee_id=target_emp.id, db=db_session, current_user=hr_user)
    assert hr_view.phone == "+1-555-PRIVACY-01"

    # Finance user views record -> phone is REDACTED (None)
    fin_view = get_employee(employee_id=target_emp.id, db=db_session, current_user=fin_user)
    assert fin_view.phone is None, "Finance users must NOT receive employee's personal phone number"
    assert fin_view.full_name == "Target Worker"
    assert fin_view.employment_type == "FULL_TIME"
    assert fin_view.joining_date == date(2023, 5, 1)


def test_finance_user_cannot_access_personal_phone_list_view(db_session: Session):
    """Security Test: Finance role must NOT receive employee personal phone numbers in list view."""
    hr_user = _setup_user_with_role(db_session, "hr_audit_fin2@corp.com", ROLE_HR_ADMIN)
    fin_user = _setup_user_with_role(db_session, "fin_auditor2@corp.com", ROLE_FINANCE)
    target_user = _setup_user_with_role(db_session, "target_worker2@corp.com", ROLE_EMPLOYEE)

    create_employee(
        data=EmployeeCreate(
            employee_code="EMP-FIN-SEC-02",
            user_id=target_user.id,
            first_name="List",
            last_name="Target",
            phone="+1-555-PRIVATE-LIST",
            employment_status="ACTIVE",
        ),
        db=db_session,
        current_user=hr_user,
    )

    res = list_employees(skip=0, limit=10, db=db_session, current_user=fin_user)
    for item in res.items:
        assert item.phone is None, f"Item {item.employee_code} leaked phone number to Finance user"


def test_finance_user_can_access_own_phone(db_session: Session):
    """Security Test: A Finance user accessing their own employee profile can view their own phone number."""
    fin_user = _setup_user_with_role(db_session, "fin_self@corp.com", ROLE_FINANCE)
    fin_emp = Employee(
        employee_code="EMP-FIN-SELF",
        user_id=fin_user.id,
        full_name="Finance Officer",
        phone="+1-555-FIN-OWN",
        employment_status="ACTIVE",
    )
    db_session.add(fin_emp)
    db_session.commit()

    self_view = get_my_employee_profile(db=db_session, current_user=fin_user)
    assert self_view.phone == "+1-555-FIN-OWN", "User must be able to view their own personal phone number"


def test_finance_user_cannot_modify_or_deactivate_employees(db_session: Session):
    """Privilege Escalation Test: Finance users cannot modify other employees or deactivate accounts."""
    fin_user = _setup_user_with_role(db_session, "fin_actor@corp.com", ROLE_FINANCE)
    target_user = _setup_user_with_role(db_session, "target_worker3@corp.com", ROLE_EMPLOYEE)
    target_emp = Employee(employee_code="EMP-TARGET-3", user_id=target_user.id, full_name="Worker 3")
    db_session.add(target_emp)
    db_session.commit()

    # Modify attempt -> FORBIDDEN
    with pytest.raises(HTTPException) as exc_info:
        update_employee(
            employee_id=target_emp.id,
            data=EmployeeUpdate(designation="CFO"),
            db=db_session,
            current_user=fin_user,
        )
    assert exc_info.value.status_code == 403

    # Deactivate attempt -> FORBIDDEN
    with pytest.raises(HTTPException) as exc_info2:
        update_employee_status(
            employee_id=target_emp.id,
            data=EmployeeStatusUpdate(employment_status="INACTIVE"),
            db=db_session,
            current_user=fin_user,
        )
    assert exc_info2.value.status_code == 403


# ============================================================================
# 2. IT SUPPORT USER DATA ACCESS TESTS
# ============================================================================

def test_it_support_cannot_access_joining_date_or_type_individual_view(db_session: Session):
    """Security Test: IT Support must NOT receive joining_date or employment_type in profile view."""
    hr_user = _setup_user_with_role(db_session, "hr_audit_it1@corp.com", ROLE_HR_ADMIN)
    it_user = _setup_user_with_role(db_session, "it_auditor1@corp.com", ROLE_IT_SUPPORT)
    target_user = _setup_user_with_role(db_session, "target_it_worker1@corp.com", ROLE_EMPLOYEE)

    target_emp = create_employee(
        data=EmployeeCreate(
            employee_code="EMP-IT-SEC-01",
            user_id=target_user.id,
            first_name="IT",
            last_name="Target",
            phone="+1-555-IT-CONTACT",
            employment_type="CONTRACT",
            joining_date=date(2022, 11, 15),
            employment_status="ACTIVE",
        ),
        db=db_session,
        current_user=hr_user,
    )

    it_view = get_employee(employee_id=target_emp.id, db=db_session, current_user=it_user)
    assert it_view.joining_date is None, "IT Support must NOT receive employee joining date"
    assert it_view.employment_type is None, "IT Support must NOT receive employee employment type"
    assert it_view.phone == "+1-555-IT-CONTACT", "IT Support must have access to work contact phone"


def test_it_support_cannot_access_joining_date_or_type_list_view(db_session: Session):
    """Security Test: IT Support must NOT receive joining_date or employment_type in list view."""
    hr_user = _setup_user_with_role(db_session, "hr_audit_it2@corp.com", ROLE_HR_ADMIN)
    it_user = _setup_user_with_role(db_session, "it_auditor2@corp.com", ROLE_IT_SUPPORT)
    target_user = _setup_user_with_role(db_session, "target_it_worker2@corp.com", ROLE_EMPLOYEE)

    create_employee(
        data=EmployeeCreate(
            employee_code="EMP-IT-SEC-02",
            user_id=target_user.id,
            first_name="IT",
            last_name="Target2",
            employment_type="INTERN",
            joining_date=date(2024, 6, 1),
            employment_status="ACTIVE",
        ),
        db=db_session,
        current_user=hr_user,
    )

    res = list_employees(skip=0, limit=10, db=db_session, current_user=it_user)
    for item in res.items:
        assert item.joining_date is None
        assert item.employment_type is None


def test_it_support_can_access_own_joining_date_and_type(db_session: Session):
    """Security Test: An IT Support user accessing their own profile receives their own full details."""
    it_user = _setup_user_with_role(db_session, "it_self@corp.com", ROLE_IT_SUPPORT)
    it_emp = Employee(
        employee_code="EMP-IT-SELF",
        user_id=it_user.id,
        full_name="IT Support Tech",
        employment_type="FULL_TIME",
        joining_date=date(2023, 1, 1),
        employment_status="ACTIVE",
    )
    db_session.add(it_emp)
    db_session.commit()

    self_view = get_my_employee_profile(db=db_session, current_user=it_user)
    assert self_view.joining_date == date(2023, 1, 1)
    assert self_view.employment_type == "FULL_TIME"


# ============================================================================
# 3. REPORTING MANAGER HIERARCHY SECURITY TESTS
# ============================================================================

def test_reporting_manager_cannot_be_self(db_session: Session):
    """Hierarchy Security: An employee cannot be set as their own reporting manager."""
    hr_user = _setup_user_with_role(db_session, "hr_cycle_self@corp.com", ROLE_HR_ADMIN)
    u = _setup_user_with_role(db_session, "worker_cycle_self@corp.com", ROLE_EMPLOYEE)
    emp = Employee(employee_code="EMP-CYCLE-SELF", user_id=u.id, full_name="Self Manager")
    db_session.add(emp)
    db_session.commit()

    with pytest.raises(HTTPException) as exc_info:
        update_employee(
            employee_id=emp.id,
            data=EmployeeUpdate(reporting_manager_id=emp.id),
            db=db_session,
            current_user=hr_user,
        )
    assert exc_info.value.status_code == 400
    assert "cannot report to themselves" in exc_info.value.detail or "own reporting manager" in exc_info.value.detail


def test_circular_reporting_direct_subordinate_rejected(db_session: Session):
    """Hierarchy Security: Manager A cannot be assigned subordinate B as their manager (2-node cycle)."""
    hr_user = _setup_user_with_role(db_session, "hr_cycle_direct@corp.com", ROLE_HR_ADMIN)
    u_a = _setup_user_with_role(db_session, "mgr_a@corp.com", ROLE_MANAGER)
    u_b = _setup_user_with_role(db_session, "sub_b@corp.com", ROLE_EMPLOYEE)

    emp_a = Employee(employee_code="EMP-CYC-A", user_id=u_a.id, full_name="Manager A")
    db_session.add(emp_a)
    db_session.commit()

    emp_b = Employee(
        employee_code="EMP-CYC-B",
        user_id=u_b.id,
        full_name="Subordinate B",
        reporting_manager_id=emp_a.id,
    )
    db_session.add(emp_b)
    db_session.commit()

    # Attempt to assign B as A's manager -> must be REJECTED (HTTP 400)
    with pytest.raises(HTTPException) as exc_info:
        update_employee(
            employee_id=emp_a.id,
            data=EmployeeUpdate(reporting_manager_id=emp_b.id),
            db=db_session,
            current_user=hr_user,
        )
    assert exc_info.value.status_code == 400
    assert "Circular reporting relationship detected" in exc_info.value.detail


def test_circular_reporting_multi_level_rejected(db_session: Session):
    """Hierarchy Security: Multi-level cycle (A -> B -> C -> A) must be detected and rejected."""
    hr_user = _setup_user_with_role(db_session, "hr_cycle_multi@corp.com", ROLE_HR_ADMIN)
    u_a = _setup_user_with_role(db_session, "mgr_node_a@corp.com", ROLE_MANAGER)
    u_b = _setup_user_with_role(db_session, "mgr_node_b@corp.com", ROLE_MANAGER)
    u_c = _setup_user_with_role(db_session, "sub_node_c@corp.com", ROLE_EMPLOYEE)

    emp_a = Employee(employee_code="EMP-NODE-A", user_id=u_a.id, full_name="Node A")
    db_session.add(emp_a)
    db_session.commit()

    emp_b = Employee(
        employee_code="EMP-NODE-B",
        user_id=u_b.id,
        full_name="Node B",
        reporting_manager_id=emp_a.id,
    )
    db_session.add(emp_b)
    db_session.commit()

    emp_c = Employee(
        employee_code="EMP-NODE-C",
        user_id=u_c.id,
        full_name="Node C",
        reporting_manager_id=emp_b.id,
    )
    db_session.add(emp_c)
    db_session.commit()

    # Attempting to assign C as A's manager must fail (creates A -> C -> B -> A cycle)
    with pytest.raises(HTTPException) as exc_info:
        update_employee(
            employee_id=emp_a.id,
            data=EmployeeUpdate(reporting_manager_id=emp_c.id),
            db=db_session,
            current_user=hr_user,
        )
    assert exc_info.value.status_code == 400
    assert "Circular reporting relationship detected" in exc_info.value.detail


def test_inactive_and_invalid_reporting_manager_rejected(db_session: Session):
    """Hierarchy Security: Inactive or non-existent employees cannot be assigned as managers."""
    hr_user = _setup_user_with_role(db_session, "hr_mgr_invalid@corp.com", ROLE_HR_ADMIN)
    u_inact = _setup_user_with_role(db_session, "inact_mgr_u@corp.com", ROLE_MANAGER)
    inact_mgr = Employee(
        employee_code="EMP-INACT-MGR",
        user_id=u_inact.id,
        full_name="Inactive Manager",
        employment_status="INACTIVE",
    )
    u_sub = _setup_user_with_role(db_session, "valid_sub_u@corp.com", ROLE_EMPLOYEE)
    sub = Employee(employee_code="EMP-VALID-SUB", user_id=u_sub.id, full_name="Subordinate")
    db_session.add_all([inact_mgr, sub])
    db_session.commit()

    # Inactive manager assignment -> 400
    with pytest.raises(HTTPException) as exc_info:
        update_employee(
            employee_id=sub.id,
            data=EmployeeUpdate(reporting_manager_id=inact_mgr.id),
            db=db_session,
            current_user=hr_user,
        )
    assert exc_info.value.status_code == 400
    assert "must be an ACTIVE employee" in exc_info.value.detail

    # Non-existent manager assignment -> 404
    with pytest.raises(HTTPException) as exc_info2:
        update_employee(
            employee_id=sub.id,
            data=EmployeeUpdate(reporting_manager_id=999999),
            db=db_session,
            current_user=hr_user,
        )
    assert exc_info2.value.status_code == 404


def test_multi_level_manager_hierarchy_access_boundaries(db_session: Session):
    """Row-Level Security: Manager M1 can access M2 (direct) and E1 (indirect), but NOT superior M0 or unrelated M3/E2."""
    u_m0 = _setup_user_with_role(db_session, "mgr_m0@corp.com", ROLE_MANAGER)
    u_m1 = _setup_user_with_role(db_session, "mgr_m1@corp.com", ROLE_MANAGER)
    u_m2 = _setup_user_with_role(db_session, "mgr_m2@corp.com", ROLE_MANAGER)
    u_e1 = _setup_user_with_role(db_session, "eng_e1@corp.com", ROLE_EMPLOYEE)
    u_m3 = _setup_user_with_role(db_session, "mgr_m3@corp.com", ROLE_MANAGER)
    u_e2 = _setup_user_with_role(db_session, "eng_e2@corp.com", ROLE_EMPLOYEE)

    m0 = Employee(employee_code="EMP-M0", user_id=u_m0.id, full_name="Executive M0")
    db_session.add(m0)
    db_session.commit()

    m1 = Employee(employee_code="EMP-M1", user_id=u_m1.id, full_name="Director M1", reporting_manager_id=m0.id)
    db_session.add(m1)
    db_session.commit()

    m2 = Employee(employee_code="EMP-M2", user_id=u_m2.id, full_name="Manager M2", reporting_manager_id=m1.id)
    db_session.add(m2)
    db_session.commit()

    e1 = Employee(employee_code="EMP-E1", user_id=u_e1.id, full_name="Engineer E1", reporting_manager_id=m2.id)
    m3 = Employee(employee_code="EMP-M3", user_id=u_m3.id, full_name="Unrelated Manager M3")
    db_session.add_all([e1, m3])
    db_session.commit()

    e2 = Employee(employee_code="EMP-E2", user_id=u_e2.id, full_name="Unrelated Engineer E2", reporting_manager_id=m3.id)
    db_session.add(e2)
    db_session.commit()

    # M1 accessing direct subordinate M2 -> ALLOWED
    view_m2 = get_employee(employee_id=m2.id, db=db_session, current_user=u_m1)
    assert view_m2.id == m2.id

    # M1 accessing indirect subordinate E1 -> ALLOWED
    view_e1 = get_employee(employee_id=e1.id, db=db_session, current_user=u_m1)
    assert view_e1.id == e1.id

    # M1 accessing superior M0 -> FORBIDDEN (HTTP 403)
    with pytest.raises(HTTPException) as exc_info:
        get_employee(employee_id=m0.id, db=db_session, current_user=u_m1)
    assert exc_info.value.status_code == 403

    # M1 accessing unrelated M3 -> FORBIDDEN (HTTP 403)
    with pytest.raises(HTTPException) as exc_info2:
        get_employee(employee_id=m3.id, db=db_session, current_user=u_m1)
    assert exc_info2.value.status_code == 403

    # M2 accessing superior M1 -> FORBIDDEN (HTTP 403)
    with pytest.raises(HTTPException) as exc_info3:
        get_employee(employee_id=m1.id, db=db_session, current_user=u_m2)
    assert exc_info3.value.status_code == 403


# ============================================================================
# 4. DEPARTMENT SECURITY & DATA ISOLATION TESTS
# ============================================================================

def test_non_hr_cannot_access_inactive_department_details(db_session: Session):
    """Department Security: Inactive department details cannot be accessed by normal employees."""
    emp_user = _setup_user_with_role(db_session, "emp_dept_sec@corp.com", ROLE_EMPLOYEE)
    inact_dept = Department(name="Dissolved Research", code="DIS-RES", is_active=False)
    db_session.add(inact_dept)
    db_session.commit()

    with pytest.raises(HTTPException) as exc_info:
        get_department(department_id=inact_dept.id, db=db_session, current_user=emp_user)
    assert exc_info.value.status_code == 403
    assert "Inactive department details are restricted" in exc_info.value.detail


def test_non_hr_cannot_filter_inactive_departments(db_session: Session):
    """Department Security: Non-HR users cannot explicitly query inactive departments."""
    emp_user = _setup_user_with_role(db_session, "emp_dept_filter@corp.com", ROLE_EMPLOYEE)
    with pytest.raises(HTTPException) as exc_info:
        list_departments(is_active=False, db=db_session, current_user=emp_user)
    assert exc_info.value.status_code == 403
    assert "Inactive department records are restricted" in exc_info.value.detail


def test_employee_cannot_view_other_department_employees(db_session: Session):
    """Department Data Isolation: Normal employee cannot list employees of another department."""
    u_dept1 = _setup_user_with_role(db_session, "emp_in_dept1@corp.com", ROLE_EMPLOYEE)
    dept1 = Department(name="Security Operations", code="SECOPS", is_active=True)
    dept2 = Department(name="Human Resources Dept", code="HRDEPT", is_active=True)
    db_session.add_all([dept1, dept2])
    db_session.commit()

    emp1 = Employee(employee_code="EMP-D1", user_id=u_dept1.id, full_name="SecOps Analyst", department_id=dept1.id)
    db_session.add(emp1)
    db_session.commit()

    # Employee 1 querying their own department -> ALLOWED (returns self)
    res_own = get_department_employees(department_id=dept1.id, db=db_session, current_user=u_dept1)
    assert len(res_own) == 1
    assert res_own[0].id == emp1.id

    # Employee 1 querying Department 2 employees -> FORBIDDEN (HTTP 403)
    with pytest.raises(HTTPException) as exc_info:
        get_department_employees(department_id=dept2.id, db=db_session, current_user=u_dept1)
    assert exc_info.value.status_code == 403
    assert "Cannot view employees of other departments" in exc_info.value.detail


def test_department_employees_sanitized_for_finance_and_it(db_session: Session):
    """Department Data Isolation: Viewing department employees applies field sanitization for Finance and IT Support."""
    hr_user = _setup_user_with_role(db_session, "hr_dept_audit@corp.com", ROLE_HR_ADMIN)
    fin_user = _setup_user_with_role(db_session, "fin_dept_audit@corp.com", ROLE_FINANCE)
    it_user = _setup_user_with_role(db_session, "it_dept_audit@corp.com", ROLE_IT_SUPPORT)

    dept = Department(name="Data Engineering", code="DATAENG", is_active=True)
    db_session.add(dept)
    db_session.commit()

    u_worker = _setup_user_with_role(db_session, "data_worker@corp.com", ROLE_EMPLOYEE)
    create_employee(
        data=EmployeeCreate(
            employee_code="EMP-DATA-01",
            user_id=u_worker.id,
            first_name="Data",
            last_name="Worker",
            phone="+1-555-DATA-WORKER",
            department_id=dept.id,
            designation="ETL Developer",
            employment_type="CONTRACTOR",
            joining_date=date(2023, 8, 1),
            employment_status="ACTIVE",
        ),
        db=db_session,
        current_user=hr_user,
    )

    # Finance viewing department employees -> phone is REDACTED
    fin_dept_list = get_department_employees(department_id=dept.id, db=db_session, current_user=fin_user)
    assert len(fin_dept_list) >= 1
    target_fin = [e for e in fin_dept_list if e.employee_code == "EMP-DATA-01"][0]
    assert target_fin.phone is None, "Finance viewing department employees leaked phone"
    assert target_fin.employment_type == "CONTRACTOR"

    # IT Support viewing department employees -> joining_date and employment_type are REDACTED
    it_dept_list = get_department_employees(department_id=dept.id, db=db_session, current_user=it_user)
    assert len(it_dept_list) >= 1
    target_it = [e for e in it_dept_list if e.employee_code == "EMP-DATA-01"][0]
    assert target_it.joining_date is None, "IT Support viewing department employees leaked joining_date"
    assert target_it.employment_type is None, "IT Support viewing department employees leaked employment_type"
    assert target_it.phone == "+1-555-DATA-WORKER"
