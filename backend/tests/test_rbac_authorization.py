import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_user,
    get_current_active_user,
    require_roles,
    require_permissions,
    get_user_permissions,
)
from app.core.security import create_access_token, create_refresh_token
from app.core.roles_data import (
    ROLE_SUPER_ADMIN,
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_EMPLOYEE,
    ROLE_FINANCE,
    ROLE_IT_SUPPORT,
    ROLE_PERMISSIONS_MATRIX,
)
from app.core.seed import seed_roles_and_permissions
from app.core.bootstrap import bootstrap_admin_user
from app.models.user import User
from app.models.role import Role
from app.services.auth_service import auth_service
from app.schemas.auth import RegisterRequest


def test_seed_roles_and_permissions(db_session: Session):
    """Test idempotent seeding of all enterprise roles and permissions."""
    counts = seed_roles_and_permissions(db_session)
    assert counts["roles_seeded"] >= 6
    assert counts["permissions_seeded"] >= 15

    # Run a second time to ensure idempotency
    counts_repeat = seed_roles_and_permissions(db_session)
    assert counts_repeat["roles_seeded"] >= 6


def test_unauthenticated_request_receives_401(db_session: Session):
    """12. Test that unauthenticated request without token receives HTTP 401."""
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(credentials=None, db=db_session)
    assert exc_info.value.status_code == 401
    assert "Missing or invalid authentication token" in exc_info.value.detail


def test_refresh_token_rejected_as_access_token(db_session: Session):
    """7. Test that passing a refresh token to an access-protected dependency is rejected with 401."""
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="type_check@enterprise.com", password="TypeCheckPass@123")
    )
    refresh_token_str, _, _ = create_refresh_token(subject=user.id)
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=refresh_token_str)

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(credentials=creds, db=db_session)
    assert exc_info.value.status_code == 401
    assert "access token required" in exc_info.value.detail.lower()


def test_valid_access_token_resolves_user(db_session: Session):
    """5. Test that valid access token successfully resolves the user."""
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="valid_token@enterprise.com", password="ValidTokenPass@123")
    )
    access_token = create_access_token(subject=user.id)
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=access_token)

    current_user = get_current_user(credentials=creds, db=db_session)
    assert current_user.id == user.id
    assert current_user.email == "valid_token@enterprise.com"


def test_require_roles_allows_authorized_role(db_session: Session):
    """14. Test that a user possessing the required role can access the route."""
    seed_roles_and_permissions(db_session)
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="manager_role@enterprise.com", password="ManagerPass@123")
    )
    # Assign MANAGER role
    manager_role = db_session.query(Role).filter_by(name=ROLE_MANAGER).first()
    user.roles.append(manager_role)
    db_session.commit()

    # Checking requirement for MANAGER or SUPER_ADMIN
    checker = require_roles(ROLE_MANAGER, ROLE_SUPER_ADMIN)
    result_user = checker(user=user)
    assert result_user.id == user.id


def test_require_roles_denies_insufficient_role(db_session: Session):
    """13. Test that user lacking required role receives HTTP 403."""
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="standard_emp@enterprise.com", password="StandardPass@123")
    )
    # Standard employee only has EMPLOYEE role
    checker = require_roles(ROLE_FINANCE, ROLE_SUPER_ADMIN)
    with pytest.raises(HTTPException) as exc_info:
        checker(user=user)
    assert exc_info.value.status_code == 403
    assert "Operation not permitted" in exc_info.value.detail


def test_require_permissions_allows_permitted_user(db_session: Session):
    """14. Test that user with assigned permissions can access route."""
    seed_roles_and_permissions(db_session)
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="hr_user@enterprise.com", password="HrAdminPass@123")
    )
    hr_role = db_session.query(Role).filter_by(name=ROLE_HR_ADMIN).first()
    user.roles.append(hr_role)
    db_session.commit()

    # HR_ADMIN has hr.leave.approve permission
    checker = require_permissions("hr.leave.approve")
    result = checker(user=user)
    assert result.id == user.id


def test_require_permissions_denies_missing_permission(db_session: Session):
    """13. Test that user missing a required permission receives HTTP 403."""
    seed_roles_and_permissions(db_session)
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="finance_user@enterprise.com", password="FinancePass@123")
    )
    fin_role = db_session.query(Role).filter_by(name=ROLE_FINANCE).first()
    user.roles.append(fin_role)
    db_session.commit()

    # FINANCE does not have users.delete
    checker = require_permissions("users.delete")
    with pytest.raises(HTTPException) as exc_info:
        checker(user=user)
    assert exc_info.value.status_code == 403
    assert "Missing permissions" in exc_info.value.detail


def test_super_admin_bypasses_all_rbac_checks(db_session: Session):
    """Test that SUPER_ADMIN can access any role- or permission-restricted route."""
    seed_roles_and_permissions(db_session)
    admin_user = bootstrap_admin_user(
        db_session,
        email="root_admin@enterprise.com",
        password="SuperAdminPass@2026",
    )

    # Check arbitrary role requirement
    role_checker = require_roles(ROLE_FINANCE)
    assert role_checker(user=admin_user).id == admin_user.id

    # Check arbitrary permission requirement
    perm_checker = require_permissions("it.tickets.manage", "finance.expense.approve")
    assert perm_checker(user=admin_user).id == admin_user.id


def test_bootstrap_admin_validation_and_idempotency(db_session: Session):
    """5. Test initial admin bootstrap validation and idempotent behavior."""
    # Weak password rejected
    with pytest.raises(ValueError) as exc_info:
        bootstrap_admin_user(db_session, "admin@test.com", "weak")
    assert "validation failed" in str(exc_info.value)

    # Valid bootstrap
    admin = bootstrap_admin_user(
        db_session,
        email="bootstrapped_admin@enterprise.com",
        password="StrongAdminPassword@123",
    )
    assert admin.id is not None
    assert any(r.name == ROLE_SUPER_ADMIN for r in admin.roles)

    # Re-running with same email updates/confirms admin without error
    admin_repeat = bootstrap_admin_user(
        db_session,
        email="bootstrapped_admin@enterprise.com",
        password="StrongAdminPassword@123",
    )
    assert admin_repeat.id == admin.id
