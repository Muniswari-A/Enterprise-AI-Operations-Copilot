from typing import List, Optional
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.api.deps import get_current_active_user, require_permissions
from app.models.user import User
from app.schemas.communication import NotificationRead, NotificationCount
from app.services.notification_service import notification_service

router = APIRouter(prefix="/notifications", tags=["In-App Notification Management"])


class BroadcastNotificationRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    message: str = Field(..., min_length=2)
    category: str = Field(default="ANNOUNCEMENT", max_length=64)
    target_role: Optional[str] = Field(None, description="Optional target role (e.g. EMPLOYEE, MANAGER), or null for all")


@router.get(
    "",
    response_model=List[NotificationRead],
    dependencies=[Depends(require_permissions(["communication.notifications.read"]))],
)
def list_user_notifications(
    is_read: Optional[bool] = Query(None, description="Filter by read/unread status"),
    category: Optional[str] = Query(None, description="Filter by category (LEAVE, RESIGNATION, etc.)"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    List notifications for the authenticated user.
    """
    return notification_service.list_user_notifications(
        db, current_user, is_read=is_read, category=category, skip=skip, limit=limit
    )


@router.get(
    "/unread-count",
    response_model=NotificationCount,
    dependencies=[Depends(require_permissions(["communication.notifications.read"]))],
)
def get_unread_notification_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Get the total count of unread notifications for the authenticated user.
    """
    count = notification_service.get_unread_count(db, current_user)
    return NotificationCount(unread_count=count)


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationRead,
    dependencies=[Depends(require_permissions(["communication.notifications.read"]))],
)
def mark_notification_as_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Mark a specific notification as read.
    """
    return notification_service.mark_as_read(db, notification_id, current_user)


@router.post(
    "/mark-all-read",
    dependencies=[Depends(require_permissions(["communication.notifications.read"]))],
)
def mark_all_notifications_as_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Mark all unread notifications for the authenticated user as read.
    """
    count = notification_service.mark_all_as_read(db, current_user)
    return {"detail": f"Successfully marked {count} notifications as read", "marked_count": count}


@router.post(
    "/broadcast",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permissions(["communication.notifications.manage"]))],
)
def broadcast_notification(
    data: BroadcastNotificationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Broadcast a notification to users across the enterprise. Requires HR Admin or Super Admin.
    """
    count = notification_service.broadcast_notification(
        db,
        title=data.title,
        message=data.message,
        category=data.category,
        target_role=data.target_role,
        current_user=current_user,
    )
    return {"detail": f"Notification successfully broadcasted to {count} user(s)", "recipients_count": count}
