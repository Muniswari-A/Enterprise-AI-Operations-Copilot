import re
from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.user import User
from app.models.role import Role
from app.core.security import (
    get_password_hash,
    verify_password,
    validate_password_complexity,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_token_identifier,
)
from app.core.roles_data import ROLE_EMPLOYEE
from app.repositories.user_repository import user_repository
from app.repositories.refresh_token_repository import refresh_token_repository
from app.schemas.auth import RegisterRequest, TokenResponse


class AuthService:
    def normalize_email(self, email: str) -> str:
        """Sanitize and normalize email address."""
        email = email.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid email address format.",
            )
        return email

    def register_user(self, db: Session, obj_in: RegisterRequest) -> User:
        """
        Register a new user account with strict complexity checks.
        Never assigns privileged or administrative roles.
        """
        email = self.normalize_email(obj_in.email)

        # Validate password complexity
        is_valid, error_msg = validate_password_complexity(obj_in.password)
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=error_msg,
            )

        # Check duplicate email
        existing_user = user_repository.get_by_email(db, email)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="An account with this email address already exists.",
            )

        # Ensure default EMPLOYEE role is assigned
        stmt = select(Role).where(Role.name == ROLE_EMPLOYEE)
        default_role = db.scalar(stmt)
        if not default_role:
            default_role = Role(name=ROLE_EMPLOYEE, description="Standard employee access")
            db.add(default_role)
            db.flush()

        hashed_pwd = get_password_hash(obj_in.password)
        user = User(
            email=email,
            hashed_password=hashed_pwd,
            is_active=True,
            is_verified=False,
        )
        user.roles.append(default_role)
        db.add(user)
        try:
            db.commit()
            db.refresh(user)
            return user
        except Exception:
            db.rollback()
            raise

    def authenticate_user(self, db: Session, email: str, password: str) -> User:
        """
        Authenticate user credentials.
        Returns User on success; raises 401 without revealing whether the account exists.
        """
        try:
            normalized_email = self.normalize_email(email)
        except HTTPException:
            # Generic response for malformed or non-existent
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        stmt = (
            select(User)
            .where(User.email == normalized_email)
            .options(selectinload(User.roles).selectinload(Role.permissions))
        )
        user = db.scalar(stmt)

        # Constant-time-like behavior: always verify
        if not user:
            # Dummy hash to prevent timing attacks
            verify_password(password, "$argon2id$v=19$m=65536,t=2,p=1$c29tZXNhbHQ$RdescudvJCsgqlfreSAeYQ")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is inactive. Please contact your administrator.",
            )

        return user

    def create_tokens_for_user(self, db: Session, user: User) -> TokenResponse:
        """Generate access and refresh tokens, persisting the refresh token."""
        role_names = [r.name for r in user.roles]
        access_token = create_access_token(
            subject=user.id,
            extra_claims={"email": user.email, "roles": role_names},
        )
        refresh_token_str, jti, expires_at = create_refresh_token(subject=user.id)

        # Persist refresh token hash
        token_hash = hash_token_identifier(refresh_token_str)
        refresh_token_repository.create_token(
            db,
            user_id=user.id,
            jti=jti,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token_str,
            token_type="bearer",
        )

    def refresh_access_token(self, db: Session, refresh_token_str: str) -> TokenResponse:
        """
        Validate and rotate refresh token.
        Detects reuse and revokes compromised sessions.
        """
        try:
            payload = decode_token(refresh_token_str)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type: expected refresh token.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        jti = payload.get("jti")
        user_id_str = payload.get("sub")
        if not jti or not user_id_str:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Malformed token claims.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        user_id = int(user_id_str)
        token_record = refresh_token_repository.get_by_jti(db, jti)

        if not token_record:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token not recognized or already purged.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Token reuse detection
        if token_record.is_revoked:
            # Revoke all sessions for this user due to potential token theft
            refresh_token_repository.revoke_all_for_user(db, user_id)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Revoked token reuse detected. All active sessions have been terminated for security.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Check expiration against database record
        now = datetime.now(timezone.utc)
        record_exp = token_record.expires_at
        if record_exp.tzinfo is None:
            record_exp = record_exp.replace(tzinfo=timezone.utc)

        if record_exp < now:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has expired.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Verify hash match
        if token_record.token_hash != hash_token_identifier(refresh_token_str):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token hash verification failed.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Atomic Rotation: atomically claim and revoke the token to prevent concurrent replay race conditions
        claimed = refresh_token_repository.atomic_claim_and_revoke(db, jti)
        if not claimed:
            # Another concurrent transaction claimed this token first!
            # Revoke all sessions due to concurrent replay detection
            refresh_token_repository.revoke_all_for_user(db, user_id)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Concurrent token rotation or reuse detected. All active sessions have been terminated for security.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Fetch user
        stmt = (
            select(User)
            .where(User.id == user_id)
            .options(selectinload(User.roles).selectinload(Role.permissions))
        )
        user = db.scalar(stmt)
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Associated user account is non-existent or inactive.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return self.create_tokens_for_user(db, user)

    def logout_user(self, db: Session, refresh_token_str: Optional[str], user_id: Optional[int]) -> bool:
        """Revoke refresh token on logout."""
        if refresh_token_str:
            try:
                payload = decode_token(refresh_token_str)
                jti = payload.get("jti")
                if jti:
                    refresh_token_repository.revoke_by_jti(db, jti)
                    return True
            except Exception:
                pass

        if user_id:
            refresh_token_repository.revoke_all_for_user(db, user_id)
            return True

        return False


auth_service = AuthService()
