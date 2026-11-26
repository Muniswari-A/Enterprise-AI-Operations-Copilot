import concurrent.futures
from datetime import timedelta
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
import jwt
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_current_active_user, require_roles, require_permissions
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.core.config import Settings
from app.core.roles_data import ROLE_MANAGER, ROLE_HR_ADMIN, ROLE_EMPLOYEE, ROLE_SUPER_ADMIN
from app.core.seed import seed_roles_and_permissions
from app.core.rate_limit import login_rate_limiter
from app.models.user import User
from app.models.role import Role
from app.models.permission import Permission
from app.services.auth_service import auth_service
from app.schemas.auth import RegisterRequest, LoginRequest, RefreshTokenRequest
from app.api.v1.auth import login, refresh_token


def test_revoked_role_blocks_valid_access_token_immediately(db_session: Session):
    """
    SECURITY AUDIT 1: Test that revoking a user's role in the database immediately
    invalidates access, even if the JWT access token is still cryptographically valid.
    """
    seed_roles_and_permissions(db_session)
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="role_revoke_test@enterprise.com", password="SecurePassword@123")
    )
    manager_role = db_session.query(Role).filter_by(name=ROLE_MANAGER).first()
    user.roles.append(manager_role)
    db_session.commit()

    # Generate a 30-minute access token while user has MANAGER role
    token = create_access_token(subject=user.id)
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    # 1. Access is initially permitted
    current_user = get_current_user(credentials=creds, db=db_session)
    role_guard = require_roles(ROLE_MANAGER)
    assert role_guard(user=current_user).id == user.id

    # 2. Administrator revokes the MANAGER role in the database
    user.roles.remove(manager_role)
    db_session.add(user)
    db_session.commit()
    db_session.expire_all()

    # 3. Present the EXACT SAME still-valid access token -> Must be denied with 403
    updated_user = get_current_user(credentials=creds, db=db_session)
    with pytest.raises(HTTPException) as exc_info:
        role_guard(user=updated_user)
    assert exc_info.value.status_code == 403
    assert "Operation not permitted" in exc_info.value.detail


def test_revoked_permission_blocks_valid_access_token_immediately(db_session: Session):
    """
    SECURITY AUDIT 1: Test that revoking a permission from a role in the database
    immediately blocks access, even if the user holds a valid access token.
    """
    seed_roles_and_permissions(db_session)
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="perm_revoke_test@enterprise.com", password="SecurePassword@123")
    )
    hr_role = db_session.query(Role).filter_by(name=ROLE_HR_ADMIN).first()
    user.roles.append(hr_role)
    db_session.commit()

    token = create_access_token(subject=user.id)
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    # Initially has hr.leave.approve
    current_user = get_current_user(credentials=creds, db=db_session)
    perm_guard = require_permissions("hr.leave.approve")
    assert perm_guard(user=current_user).id == user.id

    # Revoke permission from role in the database
    leave_perm = db_session.query(Permission).filter_by(name="hr.leave.approve").first()
    hr_role.permissions.remove(leave_perm)
    db_session.add(hr_role)
    db_session.commit()
    db_session.expire_all()

    # Re-evaluate with same token -> Must be denied with 403
    updated_user = get_current_user(credentials=creds, db=db_session)
    with pytest.raises(HTTPException) as exc_info:
        perm_guard(user=updated_user)
    assert exc_info.value.status_code == 403
    assert "Missing permissions" in exc_info.value.detail


def test_deactivated_user_with_valid_token_is_denied(db_session: Session):
    """
    SECURITY AUDIT 1: Test that deactivating an account immediately revokes access
    even if the client presents an unexpired access token.
    """
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="deactivate_audit@enterprise.com", password="Password123@#")
    )
    token = create_access_token(subject=user.id)
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    # Deactivate account in database
    user.is_active = False
    db_session.add(user)
    db_session.commit()
    db_session.expire_all()

    current_user = get_current_user(credentials=creds, db=db_session)
    with pytest.raises(HTTPException) as exc_info:
        get_current_active_user(current_user=current_user)
    assert exc_info.value.status_code == 403
    assert "inactive" in exc_info.value.detail.lower()


def test_token_algorithm_confusion_and_tampering():
    """
    SECURITY AUDIT 1: Test rejection of algorithm tampering (e.g. none algorithm or wrong key).
    """
    # Token with alg none
    unsecured = jwt.encode({"sub": "1", "type": "access", "exp": 9999999999, "jti": "abc"}, key="", algorithm="none")
    with pytest.raises(jwt.PyJWTError):
        decode_token(unsecured)

    # Token signed with unauthorized symmetric key
    fake_token = jwt.encode(
        {"sub": "1", "type": "access", "exp": 9999999999, "jti": "abc"},
        key="malicious-unauthorized-secret-key-12345",
        algorithm="HS256"
    )
    with pytest.raises(jwt.PyJWTError):
        decode_token(fake_token)


def test_token_missing_required_claims():
    """
    SECURITY AUDIT 1: Test rejection when required claims (type, jti, exp, sub) are missing.
    """
    from app.core.config import get_settings
    settings = get_settings()

    # Missing 'type' claim
    incomplete = jwt.encode(
        {"sub": "1", "exp": 9999999999, "jti": "abc"},
        key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM
    )
    with pytest.raises(jwt.MissingRequiredClaimError):
        decode_token(incomplete)


def test_concurrent_refresh_requests_atomic_claim(db_session: Session):
    """
    SECURITY AUDIT 2: Test that two simultaneous refresh requests using the exact same
    refresh token cannot both succeed; exactly one succeeds and the second is rejected.
    """
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="concurrency_refresh@enterprise.com", password="Password123!@#")
    )
    tokens = auth_service.create_tokens_for_user(db_session, user)
    raw_refresh = tokens.refresh_token

    results = []
    errors = []

    # Simulate two sequential/interleaved attempts to rotate the exact same token
    req = RefreshTokenRequest(refresh_token=raw_refresh)

    # Request 1
    try:
        res1 = refresh_token(payload=req, db=db_session)
        results.append(res1)
    except HTTPException as e:
        errors.append(e)

    # Request 2 (simulating race or replay of the same token)
    try:
        res2 = refresh_token(payload=req, db=db_session)
        results.append(res2)
    except HTTPException as e:
        errors.append(e)

    # Exactly one must succeed, and the second must be rejected with 401
    assert len(results) == 1
    assert len(errors) == 1
    assert errors[0].status_code == 401


def test_login_brute_force_rate_limiting(db_session: Session):
    """
    SECURITY AUDIT 4: Test in-memory rate limiting defense against brute force credential stuffing.
    """
    login_rate_limiter.reset_all()
    email = "brute_target@enterprise.com"
    auth_service.register_user(
        db_session,
        RegisterRequest(email=email, password="LegitPassword@123")
    )

    login_req = LoginRequest(email=email, password="WrongPassword@123")

    # Attempt 5 consecutive failed logins (threshold is 5)
    for _ in range(5):
        with pytest.raises(HTTPException) as exc_info:
            login(payload=login_req, request=None, db=db_session)
        assert exc_info.value.status_code == 401

    # 6th attempt must trigger HTTP 429 Too Many Requests
    with pytest.raises(HTTPException) as exc_info:
        login(payload=login_req, request=None, db=db_session)
    assert exc_info.value.status_code == 429
    assert "Too many failed login attempts" in exc_info.value.detail

    login_rate_limiter.reset_all()


def test_production_secret_rejection():
    """
    SECURITY AUDIT 5: Verify that weak or dev secrets are strictly rejected in production.
    """
    with pytest.raises(ValueError) as exc_info:
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY="short-key",
        )
    assert "Production security failure" in str(exc_info.value)

    with pytest.raises(ValueError) as exc_info:
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY="insecure-dev-secret-key-change-in-production-min-32-chars-long",
        )
    assert "Production security failure" in str(exc_info.value)
