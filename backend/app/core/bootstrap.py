import argparse
import sys
from typing import Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import SessionLocal
from app.models.user import User
from app.models.role import Role
from app.core.security import get_password_hash, validate_password_complexity
from app.core.roles_data import ROLE_SUPER_ADMIN
from app.core.seed import seed_roles_and_permissions


def bootstrap_admin_user(
    db: Session,
    email: str,
    password: str,
) -> User:
    """
    Bootstrap the initial SUPER_ADMIN user account safely.
    Validates password complexity, ensures roles exist, and commits.
    """
    # 1. Validate password complexity
    is_valid, error_msg = validate_password_complexity(password)
    if not is_valid:
        raise ValueError(f"Admin password validation failed: {error_msg}")

    # 2. Ensure roles and permissions are seeded
    seed_roles_and_permissions(db)

    # 3. Retrieve SUPER_ADMIN role
    admin_role = db.scalar(select(Role).where(Role.name == ROLE_SUPER_ADMIN))
    if not admin_role:
        raise RuntimeError(f"Required role '{ROLE_SUPER_ADMIN}' not found after seeding.")

    # 4. Check for existing user
    stmt = select(User).where(User.email == email)
    user = db.scalar(stmt)

    if user:
        # User exists: ensure SUPER_ADMIN role is attached, do NOT overwrite existing password
        if admin_role not in user.roles:
            user.roles.append(admin_role)
        user.is_active = True
        user.is_verified = True
        # Do not overwrite user.hashed_password if user already exists
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    # 5. Create new SUPER_ADMIN user
    new_admin = User(
        email=email,
        hashed_password=get_password_hash(password),
        is_active=True,
        is_verified=True,
    )
    new_admin.roles.append(admin_role)
    db.add(new_admin)
    try:
        db.commit()
        db.refresh(new_admin)
        return new_admin
    except Exception:
        db.rollback()
        raise
