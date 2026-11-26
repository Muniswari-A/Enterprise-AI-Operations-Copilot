import logging
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.permission import Permission
from app.models.role import Role
from app.core.roles_data import ALL_PERMISSIONS, ROLE_PERMISSIONS_MATRIX

logger = logging.getLogger(__name__)


def seed_roles_and_permissions(db: Session) -> dict[str, int]:
    """
    Idempotently seeds all standard permissions and roles into the database.
    Returns counts of permissions and roles processed.
    """
    # 1. Seed Permissions
    permissions_map: dict[str, Permission] = {}
    for perm_name, perm_desc in ALL_PERMISSIONS.items():
        stmt = select(Permission).where(Permission.name == perm_name)
        existing_perm = db.scalar(stmt)
        if not existing_perm:
            perm = Permission(name=perm_name, description=perm_desc)
            db.add(perm)
            permissions_map[perm_name] = perm
        else:
            if existing_perm.description != perm_desc:
                existing_perm.description = perm_desc
                db.add(existing_perm)
            permissions_map[perm_name] = existing_perm

    db.flush()

    # 2. Seed Roles and assign permissions
    roles_count = 0
    for role_name, required_perms in ROLE_PERMISSIONS_MATRIX.items():
        stmt = select(Role).where(Role.name == role_name)
        role = db.scalar(stmt)
        if not role:
            role = Role(
                name=role_name,
                description=f"Enterprise {role_name} security role",
            )
            db.add(role)
            db.flush()

        # Update role permissions to match matrix
        current_perms = set(p.name for p in role.permissions)
        target_perms = set(required_perms)

        # Add missing permissions
        for p_name in target_perms - current_perms:
            if p_name in permissions_map:
                role.permissions.append(permissions_map[p_name])

        roles_count += 1

    try:
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to seed roles and permissions: {e}")
        raise

    return {
        "permissions_seeded": len(permissions_map),
        "roles_seeded": roles_count,
    }
