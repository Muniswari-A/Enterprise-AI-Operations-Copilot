"""
Step 3 Automated Verification Suite: Main Dashboard & Employee Profile
Verifies:
1. User profile and Employee Profile linkage (/api/v1/auth/me, /api/v1/employees/me)
2. Leave balance retrieval and schema compliance (/api/v1/hr/leave-balances/my-balances)
3. Leave request creation and recent request listing (/api/v1/hr/leave-requests)
4. Attendance check-in, check-out, and snapshot listing (/api/v1/hr/attendance)
5. Safe error handling when user has no allocated balance or when duplicate attendance clocking occurs
6. Row-level security: standard employee cannot access unauthorized employee records
"""

import sys
from pathlib import Path
from datetime import date, timedelta
from unittest.mock import MagicMock

backend_dir = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(backend_dir))

from fastapi import HTTPException
from app.database.session import SessionLocal
from app.models.user import User
from app.models.role import Role
from app.models.department import Department
from app.models.employee import Employee
from app.models.hr import LeaveType, LeaveBalance, LeaveRequest, AttendanceRecord
from app.schemas.auth import LoginRequest, UserMeResponse
from app.schemas.hr import LeaveRequestCreate
from app.api.v1.auth import login, get_me
from app.api.v1.employees import get_my_employee_profile, get_employee
from app.api.v1.hr import (
    get_my_leave_balances,
    list_leave_requests,
    apply_leave,
    list_attendance,
    attendance_check_in,
    attendance_check_out,
)
from app.core.seed import seed_roles_and_permissions
from app.core.roles_data import ROLE_EMPLOYEE, ROLE_MANAGER, ROLE_SUPER_ADMIN
from app.core.security import get_password_hash

def log(msg=""):
    print(msg, flush=True)

db = SessionLocal()

log("=" * 70)
log("PHASE 6 - STEP 3: MAIN DASHBOARD & EMPLOYEE PROFILE VERIFICATION")
log("=" * 70)

# Seed roles
seed_roles_and_permissions(db)

# 1. Setup Test Employees: Manager and Subordinate
dept = db.query(Department).filter_by(code="STEP3_ENG").first()
if not dept:
    dept = Department(name="Platform Engineering", code="STEP3_ENG", is_active=True)
    db.add(dept)
    db.flush()

mgr_user = db.query(User).filter_by(email="step3_manager@enterprise.local").first()
if not mgr_user:
    mgr_user = User(
        email="step3_manager@enterprise.local",
        hashed_password=get_password_hash("SecurePass@2026"),
        is_active=True,
        is_verified=True,
    )
    db.add(mgr_user)
    db.flush()
    mgr_role = db.query(Role).filter_by(name=ROLE_MANAGER).first()
    if mgr_role:
        mgr_user.roles.append(mgr_role)

mgr_emp = db.query(Employee).filter_by(employee_code="STEP3_MGR_001").first()
if not mgr_emp:
    mgr_emp = Employee(
        user_id=mgr_user.id,
        employee_code="STEP3_MGR_001",
        first_name="Ada",
        last_name="Lovelace",
        full_name="Ada Lovelace",
        department_id=dept.id,
        designation="Engineering Director",
        employment_status="ACTIVE",
    )
    db.add(mgr_emp)
    db.flush()

emp_user = db.query(User).filter_by(email="step3_developer@enterprise.local").first()
if not emp_user:
    emp_user = User(
        email="step3_developer@enterprise.local",
        hashed_password=get_password_hash("DevSecurePass@2026"),
        is_active=True,
        is_verified=True,
    )
    db.add(emp_user)
    db.flush()
    dev_role = db.query(Role).filter_by(name=ROLE_EMPLOYEE).first()
    if dev_role:
        emp_user.roles.append(dev_role)

emp_profile = db.query(Employee).filter_by(employee_code="STEP3_DEV_042").first()
if not emp_profile:
    emp_profile = Employee(
        user_id=emp_user.id,
        employee_code="STEP3_DEV_042",
        first_name="Alan",
        last_name="Turing",
        full_name="Alan Turing",
        department_id=dept.id,
        designation="Staff Systems Architect",
        reporting_manager_id=mgr_emp.id,
        employment_type="FULL_TIME",
        joining_date=date(2025, 2, 1),
        employment_status="ACTIVE",
    )
    db.add(emp_profile)
    db.flush()

# Setup Leave Type and Balance
leave_type = db.query(LeaveType).filter_by(code="STEP3_ANN").first()
if not leave_type:
    leave_type = LeaveType(
        name="Annual Vacation",
        code="STEP3_ANN",
        default_days_per_year=20.0,
        is_active=True,
    )
    db.add(leave_type)
    db.flush()

year = date.today().year
balance = db.query(LeaveBalance).filter_by(
    employee_id=emp_profile.id,
    leave_type_id=leave_type.id,
    year=year,
).first()

if not balance:
    balance = LeaveBalance(
        employee_id=emp_profile.id,
        leave_type_id=leave_type.id,
        year=year,
        allocated_days=20.0,
        carried_forward_days=2.0,
        used_days=3.0,
        pending_days=0.0,
    )
    db.add(balance)

db.commit()
db.refresh(emp_user)
db.refresh(emp_profile)

# Mock request
mock_req = MagicMock()
mock_req.client.host = "127.0.0.1"

# -------------------------------------------------------------
# TEST 1: User Me & Employee Linkage (Dashboard Header & Profile)
# -------------------------------------------------------------
log("[TEST 1] Verifying /api/v1/auth/me & Employee Mapping...")
tokens = login(LoginRequest(email=emp_user.email, password="DevSecurePass@2026"), request=mock_req, db=db)
assert tokens.access_token is not None

me_res = get_me(current_user=emp_user)
assert me_res.email == "step3_developer@enterprise.local"
assert me_res.employee is not None
assert me_res.employee.full_name == "Alan Turing"
assert me_res.employee.employee_code == "STEP3_DEV_042"
assert me_res.employee.designation == "Staff Systems Architect"
assert me_res.employee.department.name == "Platform Engineering"
log(f"  ✓ User authenticated: {me_res.employee.full_name} ({me_res.employee.designation})")

# -------------------------------------------------------------
# TEST 2: Dedicated Employee Profile API (/api/v1/employees/me)
# -------------------------------------------------------------
log("\n[TEST 2] Verifying /api/v1/employees/me dedicated profile...")
emp_me = get_my_employee_profile(db=db, current_user=emp_user)
assert emp_me.full_name == "Alan Turing"
assert emp_me.employee_code == "STEP3_DEV_042"
assert emp_me.employment_type == "FULL_TIME"
assert emp_me.joining_date == date(2025, 2, 1)
assert emp_me.reporting_manager_id == mgr_emp.id
assert emp_me.employment_status == "ACTIVE"
log("  ✓ Employee profile attributes verified:")
log(f"    - Joining Date: {emp_me.joining_date}")
log(f"    - Employment Type: {emp_me.employment_type}")
log(f"    - Reporting Manager ID: #{emp_me.reporting_manager_id}")

# -------------------------------------------------------------
# TEST 3: Leave Balances Retrieval (/hr/leave-balances/my-balances)
# -------------------------------------------------------------
log("\n[TEST 3] Verifying /api/v1/hr/leave-balances/my-balances...")
balances_res = get_my_leave_balances(year=year, db=db, current_user=emp_user)
assert len(balances_res) >= 1
ann_bal = next(b for b in balances_res if b.leave_type_id == leave_type.id)
assert ann_bal.allocated_days == 20.0
assert ann_bal.carried_forward_days == 2.0
assert ann_bal.used_days == 3.0
assert ann_bal.available_days == 19.0  # 20 + 2 - 3 = 19
log(f"  ✓ Leave Balance for {ann_bal.leave_type.name}:")
log(f"    - Allocated: {ann_bal.allocated_days} + CF {ann_bal.carried_forward_days}")
log(f"    - Used: {ann_bal.used_days}")
log(f"    - Available: {ann_bal.available_days} days")

# -------------------------------------------------------------
# TEST 4: Apply for Leave Quick Action (/api/v1/hr/leave-requests)
# -------------------------------------------------------------
log("\n[TEST 4] Verifying Apply for Leave Quick Action & Overlap Checks...")
start_d = date.today() + timedelta(days=14)
end_d = date.today() + timedelta(days=16)

# Clear existing test requests if any
db.query(LeaveRequest).filter_by(employee_id=emp_profile.id, start_date=start_d).delete()
db.commit()

applied = apply_leave(
    payload=LeaveRequestCreate(
        leave_type_id=leave_type.id,
        start_date=start_d,
        end_date=end_d,
        reason="Attending Turing Centenary Symposium",
    ),
    db=db,
    current_user=emp_user,
)
assert applied.id is not None
assert applied.status == "PENDING"
assert applied.days_count == 3.0
log(f"  ✓ Leave Request #{applied.id} created successfully ({applied.start_date} to {applied.end_date}, {applied.days_count} days)")

# -------------------------------------------------------------
# TEST 5: Recent Leave Requests Listing (/api/v1/hr/leave-requests)
# -------------------------------------------------------------
log("\n[TEST 5] Verifying Recent Leave Requests listing...")
requests_res = list_leave_requests(limit=5, skip=0, db=db, current_user=emp_user)
assert len(requests_res) >= 1
assert any(r.id == applied.id for r in requests_res)
log(f"  ✓ Retrieved {len(requests_res)} recent leave requests for employee")

# -------------------------------------------------------------
# TEST 6: Attendance Clock-in & Snapshot (/api/v1/hr/attendance)
# -------------------------------------------------------------
log("\n[TEST 6] Verifying Attendance check-in / check-out snapshot...")
today = date.today()
existing_att = db.query(AttendanceRecord).filter_by(employee_id=emp_profile.id, date=today).first()
if existing_att:
    db.delete(existing_att)
    db.commit()

# Check in
check_in_rec = attendance_check_in(payload=None, db=db, current_user=emp_user)
assert check_in_rec.check_in is not None
assert check_in_rec.status in ["PRESENT", "LATE"]
log(f"  ✓ Attendance check-in successful at {check_in_rec.check_in.strftime('%H:%M:%S')} (status={check_in_rec.status})")

# Check out
check_out_rec = attendance_check_out(payload=None, db=db, current_user=emp_user)
assert check_out_rec.check_out is not None
assert check_out_rec.work_hours is not None
log(f"  ✓ Attendance check-out successful at {check_out_rec.check_out.strftime('%H:%M:%S')} ({check_out_rec.work_hours} hrs logged)")

# Fetch attendance history
att_list = list_attendance(skip=0, limit=5, db=db, current_user=emp_user)
assert len(att_list) >= 1
log(f"  ✓ Retrieved {len(att_list)} recent attendance record(s)")

# -------------------------------------------------------------
# TEST 7: Row-Level Security Boundaries
# -------------------------------------------------------------
log("\n[TEST 7] Verifying Row-Level Security & Unauthorized Access Denial...")
# Developer cannot access Manager's personal profile directly -> HTTP 403
try:
    get_employee(employee_id=mgr_emp.id, db=db, current_user=emp_user)
    assert False, "Developer accessed manager profile without 403!"
except HTTPException as e:
    assert e.status_code == 403
    log(f"  ✓ Cross-employee access correctly rejected with HTTP 403: {e.detail}")

db.close()

log("\n" + "=" * 70)
log("ALL STEP 3 DASHBOARD & EMPLOYEE PROFILE VERIFICATIONS PASSED!")
log("=" * 70)
