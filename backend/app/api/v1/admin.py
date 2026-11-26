from typing import Optional, List
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.api.deps import get_current_active_user, require_roles
from app.models.user import User
from app.core.roles_data import ROLE_SUPER_ADMIN, ROLE_HR_ADMIN
from app.repositories.hr_repository import hr_audit_log_repository
from app.schemas.audit import AuditLogRead, AuditLogListResponse

router = APIRouter(prefix="/admin", tags=["Administrative & Audit Trail"])


@router.get(
    "/audit-logs",
    response_model=AuditLogListResponse,
    dependencies=[Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN]))],
    summary="List, search, and paginate system audit logs (Admin only)",
)
def get_audit_logs(
    entity_type: Optional[str] = Query(None, description="Filter by entity type (AUTH, EMPLOYEE, LEAVE, etc.)"),
    action: Optional[str] = Query(None, description="Filter by action (LOGIN, LOGOUT, CREATE, UPDATE, etc.)"),
    search: Optional[str] = Query(None, description="Search across entity type, action, and details"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Retrieve audit trail records. Restricted to SUPER_ADMIN and HR_ADMIN roles.
    """
    total, items = hr_audit_log_repository.list_logs(
        db,
        entity_type=entity_type,
        action=action,
        search=search,
        skip=skip,
        limit=limit,
    )

    log_reads = []
    for log in items:
        actor_email = log.actor.email if log.actor else None
        log_reads.append(
            AuditLogRead(
                id=log.id,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                action=log.action,
                actor_user_id=log.actor_user_id,
                actor_email=actor_email,
                details=log.details,
                created_at=log.created_at,
            )
        )

    return AuditLogListResponse(
        total=total,
        items=log_reads,
        skip=skip,
        limit=limit,
    )
