from typing import Callable, List, Set
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
import jwt

from app.database.session import get_db
from app.core.security import decode_token
from app.core.roles_data import ROLE_SUPER_ADMIN
from app.models.user import User
from app.models.role import Role

# Reusable HTTP Bearer auth scheme
security_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    Validate incoming Bearer JWT access token and retrieve current user
    with roles and permissions eagerly loaded.
    """
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type: access token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token subject claim is missing.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id = int(user_id_str)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token subject.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Load user from database to ensure fresh state, active status, and real DB-assigned roles
    stmt = (
        select(User)
        .where(User.id == user_id)
        .options(
            selectinload(User.roles).selectinload(Role.permissions),
            selectinload(User.employee),
        )
    )
    user = db.scalar(stmt)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User associated with token no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Ensure current authenticated user is active."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account. Contact administrator.",
        )
    return current_user


def get_user_permissions(user: User) -> Set[str]:
    """Aggregate all distinct permissions granted to the user across all their assigned roles."""
    perms: Set[str] = set()
    for role in user.roles:
        for perm in role.permissions:
            perms.add(perm.name)
    return perms


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """
    Dependency factory requiring the user to have at least one of the specified roles.
    SUPER_ADMIN always satisfies role checks.
    """
    flat_roles: List[str] = []
    for item in allowed_roles:
        if isinstance(item, (list, tuple, set)):
            flat_roles.extend([str(r) for r in item])
        else:
            flat_roles.append(str(item))

    def role_checker(user: User = Depends(get_current_active_user)) -> User:
        user_role_names = {r.name for r in user.roles}
        if ROLE_SUPER_ADMIN in user_role_names:
            return user

        if not any(r in user_role_names for r in flat_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Required roles: {', '.join(flat_roles)}",
            )
        return user

    return role_checker


def require_permissions(*required_permissions: str) -> Callable[[User], User]:
    """
    Dependency factory requiring the user to possess all specified permissions.
    SUPER_ADMIN always satisfies permission checks.
    """
    flat_permissions: List[str] = []
    for item in required_permissions:
        if isinstance(item, (list, tuple, set)):
            flat_permissions.extend([str(p) for p in item])
        else:
            flat_permissions.append(str(item))

    def permission_checker(user: User = Depends(get_current_active_user)) -> User:
        user_role_names = {r.name for r in user.roles}
        if ROLE_SUPER_ADMIN in user_role_names:
            return user

        user_perms = get_user_permissions(user)
        missing = [p for p in flat_permissions if p not in user_perms]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Missing permissions: {', '.join(missing)}",
            )
        return user

    return permission_checker
