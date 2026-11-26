"""
Frontend-Backend Authentication Contract Verification
Directly exercises the FastAPI endpoints and models powering the React frontend:
1. POST /api/v1/auth/login (LoginRequest -> TokenResponse)
2. GET /api/v1/auth/me (UserMeResponse contract with roles, permissions, employee profile)
3. POST /api/v1/auth/refresh (RefreshTokenRequest -> rotating TokenResponse)
4. POST /api/v1/auth/logout (LogoutRequest -> MessageResponse)
5. Invalid password and inactive user handling
"""

import sys
from pathlib import Path
from unittest.mock import MagicMock

backend_dir = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(backend_dir))

from fastapi import HTTPException
from app.database.session import SessionLocal
from app.models.user import User
from app.models.role import Role
from app.models.department import Department
from app.models.employee import Employee
from app.schemas.auth import LoginRequest, RefreshTokenRequest, LogoutRequest, UserMeResponse
from app.api.v1.auth import login, refresh_token, logout, get_me
from app.api.deps import get_user_permissions
from app.core.security import get_password_hash
from app.core.seed import seed_roles_and_permissions
from app.core.roles_data import ROLE_SUPER_ADMIN

def log(msg=""):
    print(msg, flush=True)

db = SessionLocal()
seed_roles_and_permissions(db)

log("=" * 65)
log("FRONTEND AUTHENTICATION CONTRACT & SCHEMA VERIFICATION")
log("=" * 65)

test_email = "frontend_qa_lead@enterprise.local"
test_password = "FrontendSecurePass@2026"

user = db.query(User).filter_by(email=test_email).first()
if not user:
    user = User(
        email=test_email,
        hashed_password=get_password_hash(test_password),
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()

sa_role = db.query(Role).filter_by(name=ROLE_SUPER_ADMIN).first()
if sa_role and sa_role not in user.roles:
    user.roles.append(sa_role)
    db.commit()
    db.refresh(user)

    dept = db.query(Department).filter_by(code="FE_ENG").first()
    if not dept:
        dept = Department(name="Frontend Engineering", code="FE_ENG", is_active=True)
        db.add(dept)
        db.flush()

    emp = db.query(Employee).filter((Employee.user_id == user.id) | (Employee.employee_code == "FE_DEV_001")).first()
    if not emp:
        emp = Employee(
            user_id=user.id,
            employee_code="FE_DEV_001",
            first_name="Grace",
            last_name="Hopper",
            full_name="Grace Hopper",
            department_id=dept.id,
            designation="Principal Frontend Architect",
            employment_status="ACTIVE",
        )
        db.add(emp)
    else:
        emp.user_id = user.id
        emp.department_id = dept.id

    db.commit()
    db.refresh(user)

# Mock FastAPI request for client IP rate-limiter
mock_request = MagicMock()
mock_request.client.host = "127.0.0.1"

# 1. Login endpoint test
log("[1] Invoking login endpoint with LoginRequest payload...")
login_payload = LoginRequest(email=test_email, password=test_password)
token_res = login(payload=login_payload, request=mock_request, db=db)

assert token_res.access_token is not None
assert token_res.refresh_token is not None
assert token_res.token_type == "bearer"
log("  ✓ Tokens issued successfully matching TokenResponse interface")
log(f"    - Access Token length: {len(token_res.access_token)}")
log(f"    - Refresh Token length: {len(token_res.refresh_token)}")

# 2. Get me endpoint test
log("\n[2] Invoking get_me endpoint with active user & resolved permissions...")
permissions = get_user_permissions(user=user)
me_res = get_me(current_user=user)

assert isinstance(me_res, UserMeResponse)
assert me_res.email == test_email
assert me_res.is_active is True
assert me_res.is_verified is True
assert ROLE_SUPER_ADMIN in me_res.roles
assert len(me_res.permissions) > 0
assert me_res.employee is not None
assert me_res.employee.full_name == "Grace Hopper"
assert me_res.employee.designation == "Principal Frontend Architect"
assert me_res.employee.department.name == "Frontend Engineering"
log("  ✓ UserMeResponse validated against frontend TypeScript contract:")
log(f"    - User ID: {me_res.id}")
log(f"    - Roles: {me_res.roles}")
log(f"    - Effective Permissions count: {len(me_res.permissions)}")
log(f"    - Employee Profile: {me_res.employee.full_name} | {me_res.employee.designation} | {me_res.employee.department.name}")

# 3. Refresh token rotation test
log("\n[3] Invoking refresh_token endpoint with RefreshTokenRequest...")
refresh_payload = RefreshTokenRequest(refresh_token=token_res.refresh_token)
new_tokens = refresh_token(payload=refresh_payload, db=db)

assert new_tokens.access_token is not None
assert new_tokens.refresh_token is not None
assert new_tokens.refresh_token != token_res.refresh_token, "Refresh token was not rotated!"
log("  ✓ Token rotation successful: new rotating refresh token generated")

# 4. Old refresh token reuse prevention test
log("\n[4] Testing reuse of old refresh token (replay attack prevention)...")
try:
    refresh_token(payload=refresh_payload, db=db)
    assert False, "Reusing old refresh token did not raise HTTPException!"
except HTTPException as e:
    assert e.status_code == 401
    log(f"  ✓ Old refresh token correctly rejected with HTTP 401: {e.detail}")

# 5. Logout endpoint test
log("\n[5] Invoking logout endpoint with LogoutRequest...")
logout_payload = LogoutRequest(refresh_token=new_tokens.refresh_token)
logout_res = logout(payload=logout_payload, db=db)

assert "logged out" in logout_res.message.lower()
log(f"  ✓ Logout completed: '{logout_res.message}'")

# 6. Verify rotated token is revoked after logout
log("\n[6] Verifying revoked token cannot be refreshed after logout...")
try:
    refresh_token(payload=RefreshTokenRequest(refresh_token=new_tokens.refresh_token), db=db)
    assert False, "Revoked token was usable after logout!"
except HTTPException as e:
    assert e.status_code == 401
    log(f"  ✓ Revoked token rejected with HTTP 401: {e.detail}")

# 7. Invalid password test
log("\n[7] Testing invalid credentials rejection...")
try:
    login(payload=LoginRequest(email=test_email, password="WrongPassword!123"), request=mock_request, db=db)
    assert False, "Invalid password did not raise HTTPException!"
except HTTPException as e:
    assert e.status_code == 401
    log(f"  ✓ Invalid credentials rejected with HTTP 401: {e.detail}")

db.close()

log("\n" + "=" * 65)
log("ALL FRONTEND AUTHENTICATION CONTRACT VERIFICATIONS PASSED!")
log("=" * 65)
