from typing import Optional
from fastapi import APIRouter, Depends, Request, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services.auth_service import auth_service
from app.core.rate_limit import login_rate_limiter
from app.api.deps import get_current_active_user, get_user_permissions
from app.models.user import User
from app.repositories.hr_repository import hr_audit_log_repository
from app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    TokenResponse,
    RefreshTokenRequest,
    LogoutRequest,
    MessageResponse,
    UserMeResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new standard user account",
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
):
    """
    Register a standard user account.
    Validates password complexity and email uniqueness.
    Privileged administrative roles cannot be assigned via registration.
    """
    user = auth_service.register_user(db, payload)
    return MessageResponse(
        message=f"User account '{user.email}' created successfully. Please login to continue."
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate user and issue JWT token pair",
)
def login(
    payload: LoginRequest,
    request: Request = None,
    db: Session = Depends(get_db),
):
    """
    Authenticate credentials using Argon2id with rate-limiting defense.
    Returns access token and rotating refresh token.
    """
    client_ip = request.client.host if (request and request.client) else "direct"
    rate_key = f"{client_ip}:{payload.email.strip().lower()}"

    # Check brute-force attempts
    login_rate_limiter.check_rate_limit(rate_key)

    try:
        user = auth_service.authenticate_user(db, payload.email, payload.password)
        login_rate_limiter.record_success(rate_key)
        tokens = auth_service.create_tokens_for_user(db, user)
        # Log successful authentication in audit trail
        try:
            hr_audit_log_repository.log(
                db,
                entity_type="AUTH",
                entity_id=user.id,
                action="LOGIN",
                actor_user_id=user.id,
                details=f"Successful login for user '{user.email}' from IP {client_ip}",
            )
            db.commit()
        except Exception:
            db.rollback()
        return tokens
    except HTTPException:
        login_rate_limiter.record_failure(rate_key)
        raise


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate refresh token and issue new access token",
)
def refresh_token(
    payload: RefreshTokenRequest,
    db: Session = Depends(get_db),
):
    """
    Validate refresh token and issue a fresh access and rotated refresh token.
    Detects revoked token reuse and terminates compromised sessions.
    """
    return auth_service.refresh_access_token(db, payload.refresh_token)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke refresh token session",
)
def logout(
    payload: LogoutRequest,
    db: Session = Depends(get_db),
):
    """
    Revoke the specified refresh token session.
    """
    # Extract user ID from token payload if possible for audit tracking
    from app.core.security import decode_token
    user_id = None
    try:
        token_payload = decode_token(payload.refresh_token)
        if token_payload and token_payload.get("sub"):
            user_id = int(token_payload["sub"])
    except Exception:
        pass

    auth_service.logout_user(db, refresh_token_str=payload.refresh_token, user_id=None)

    if user_id:
        try:
            hr_audit_log_repository.log(
                db,
                entity_type="AUTH",
                entity_id=user_id,
                action="LOGOUT",
                actor_user_id=user_id,
                details="User logged out and revoked refresh token session",
            )
            db.commit()
        except Exception:
            db.rollback()
    return MessageResponse(message="Successfully logged out and session revoked.")


@router.get(
    "/me",
    response_model=UserMeResponse,
    summary="Retrieve authenticated user profile and permissions",
)
def get_me(
    current_user: User = Depends(get_current_active_user),
):
    """
    Return safe user profile including assigned roles and permissions.
    Never exposes password hashes or token secrets.
    """
    roles = [r.name for r in current_user.roles]
    permissions = sorted(list(get_user_permissions(current_user)))

    return UserMeResponse(
        id=current_user.id,
        email=current_user.email,
        is_active=current_user.is_active,
        is_verified=current_user.is_verified,
        roles=roles,
        permissions=permissions,
        created_at=current_user.created_at,
        employee=current_user.employee,
    )
