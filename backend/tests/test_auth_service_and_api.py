import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.services.auth_service import auth_service
from app.schemas.auth import RegisterRequest, LoginRequest, RefreshTokenRequest, LogoutRequest
from app.api.v1.auth import register, login, refresh_token, logout, get_me
from app.models.user import User
from app.models.role import Role
from app.core.roles_data import ROLE_EMPLOYEE, ROLE_SUPER_ADMIN
from app.repositories.refresh_token_repository import refresh_token_repository


def test_registration_success_and_default_role(db_session: Session):
    """16. Test successful registration and verify user gets standard EMPLOYEE role (no privilege self-assignment)."""
    req = RegisterRequest(
        email="newhire@enterprise.com",
        password="ValidPassword@2026",
    )
    user = auth_service.register_user(db_session, req)

    assert user.id is not None
    assert user.email == "newhire@enterprise.com"
    assert user.hashed_password.startswith("$argon2id$")
    assert user.is_active is True
    # Verify default role is EMPLOYEE, not SUPER_ADMIN
    assigned_roles = [r.name for r in user.roles]
    assert ROLE_EMPLOYEE in assigned_roles
    assert ROLE_SUPER_ADMIN not in assigned_roles


def test_duplicate_registration_rejected(db_session: Session):
    """17. Test that registering with an existing email returns HTTP 400."""
    req = RegisterRequest(
        email="duplicate@enterprise.com",
        password="SecurePass@1234",
    )
    auth_service.register_user(db_session, req)

    # Second attempt with same email must fail
    with pytest.raises(HTTPException) as exc_info:
        auth_service.register_user(db_session, req)
    assert exc_info.value.status_code == 400
    assert "already exists" in exc_info.value.detail


def test_registration_endpoint(db_session: Session):
    """Test register endpoint execution."""
    req = RegisterRequest(
        email="api_user@enterprise.com",
        password="ApiPassword@1234",
    )
    res = register(payload=req, db=db_session)
    assert "created successfully" in res.message


def test_successful_login(db_session: Session):
    """3. Test successful authentication returning access and refresh tokens."""
    # Register user first
    reg_req = RegisterRequest(
        email="login_user@enterprise.com",
        password="PasswordLogin@123",
    )
    auth_service.register_user(db_session, reg_req)

    # Login via endpoint
    login_req = LoginRequest(
        email="login_user@enterprise.com",
        password="PasswordLogin@123",
    )
    tokens = login(payload=login_req, db=db_session)

    assert tokens.access_token is not None
    assert tokens.refresh_token is not None
    assert tokens.token_type == "bearer"


def test_invalid_credentials_rejection(db_session: Session):
    """4. Test that wrong password or non-existent email return HTTP 401."""
    # Non-existent user
    with pytest.raises(HTTPException) as exc_info:
        auth_service.authenticate_user(db_session, "nonexistent@enterprise.com", "SomePass@123")
    assert exc_info.value.status_code == 401
    assert "Invalid email or password" in exc_info.value.detail

    # Existing user with incorrect password
    auth_service.register_user(
        db_session,
        RegisterRequest(email="exist@enterprise.com", password="CorrectPass@123")
    )
    with pytest.raises(HTTPException) as exc_info:
        auth_service.authenticate_user(db_session, "exist@enterprise.com", "WrongPassword@123")
    assert exc_info.value.status_code == 401


def test_inactive_user_cannot_authenticate(db_session: Session):
    """15. Test that deactivated/inactive users receive HTTP 403 upon login."""
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="inactive@enterprise.com", password="ActivePass@123")
    )
    # Deactivate user
    user.is_active = False
    db_session.add(user)
    db_session.commit()

    with pytest.raises(HTTPException) as exc_info:
        auth_service.authenticate_user(db_session, "inactive@enterprise.com", "ActivePass@123")
    assert exc_info.value.status_code == 403
    assert "inactive" in exc_info.value.detail.lower()


def test_refresh_token_rotation(db_session: Session):
    """8. Test refresh token rotation: old token is revoked and new pair is issued."""
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="rotation@enterprise.com", password="RotationPass@123")
    )
    initial_tokens = auth_service.create_tokens_for_user(db_session, user)

    # Perform refresh
    refresh_req = RefreshTokenRequest(refresh_token=initial_tokens.refresh_token)
    new_tokens = refresh_token(payload=refresh_req, db=db_session)

    assert new_tokens.access_token is not None
    assert new_tokens.refresh_token is not None
    assert new_tokens.refresh_token != initial_tokens.refresh_token


def test_reuse_of_old_refresh_token_rejected(db_session: Session):
    """9. Test token reuse detection: using an already rotated token triggers security alert."""
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="reuse_alert@enterprise.com", password="ReusePass@123")
    )
    tokens = auth_service.create_tokens_for_user(db_session, user)

    # First rotation succeeds
    refresh_token(payload=RefreshTokenRequest(refresh_token=tokens.refresh_token), db=db_session)

    # Replaying the OLD refresh token must be rejected with 401
    with pytest.raises(HTTPException) as exc_info:
        refresh_token(payload=RefreshTokenRequest(refresh_token=tokens.refresh_token), db=db_session)
    assert exc_info.value.status_code == 401
    assert "revoked token reuse detected" in exc_info.value.detail.lower()


def test_logout_revokes_refresh_token(db_session: Session):
    """10. Test that logout revokes refresh token so it cannot be used again."""
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="logout_test@enterprise.com", password="LogoutPass@123")
    )
    tokens = auth_service.create_tokens_for_user(db_session, user)

    # Call logout
    logout_res = logout(payload=LogoutRequest(refresh_token=tokens.refresh_token), db=db_session)
    assert "revoked" in logout_res.message

    # Attempting to refresh with the revoked token must fail
    with pytest.raises(HTTPException) as exc_info:
        refresh_token(payload=RefreshTokenRequest(refresh_token=tokens.refresh_token), db=db_session)
    assert exc_info.value.status_code == 401


def test_get_me_profile_safe_exposure(db_session: Session):
    """11. Test that GET /me returns safe profile, includes roles and permissions, and hides password."""
    user = auth_service.register_user(
        db_session,
        RegisterRequest(email="me_profile@enterprise.com", password="ProfilePass@123")
    )

    profile = get_me(current_user=user)
    assert profile.id == user.id
    assert profile.email == "me_profile@enterprise.com"
    assert profile.is_active is True
    assert ROLE_EMPLOYEE in profile.roles
    assert isinstance(profile.permissions, list)

    # Ensure hashed_password is NOT an attribute of UserMeResponse
    profile_dict = profile.model_dump()
    assert "hashed_password" not in profile_dict
    assert "password" not in profile_dict
