from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.employee import Employee
from app.models.communication import Notification
from app.repositories.communication_repository import notification_repository
from app.repositories.employee_repository import employee_repository
from app.repositories.hr_repository import hr_audit_log_repository
from app.core.roles_data import ROLE_SUPER_ADMIN, ROLE_HR_ADMIN


def _is_admin_or_hr(user: User) -> bool:
    roles = {r.name for r in user.roles}
    return ROLE_SUPER_ADMIN in roles or ROLE_HR_ADMIN in roles


class NotificationService:
    def __init__(self):
        self.repo = notification_repository

    def create_notification(
        self,
        db: Session,
        user_id: int,
        title: str,
        message: str,
        category: str = "GENERAL",
        priority: str = "NORMAL",
        reference_type: Optional[str] = None,
        reference_id: Optional[int] = None,
    ) -> Notification:
        notif_data = {
            "user_id": user_id,
            "title": title,
            "message": message,
            "category": category.strip().upper(),
            "priority": priority.strip().upper(),
            "reference_type": reference_type,
            "reference_id": reference_id,
            "is_read": False,
        }
        return self.repo.create(db, notif_data)

    def list_user_notifications(
        self,
        db: Session,
        current_user: User,
        is_read: Optional[bool] = None,
        category: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Notification]:
        return self.repo.list_for_user(
            db,
            user_id=current_user.id,
            is_read=is_read,
            category=category,
            skip=skip,
            limit=limit,
        )

    def get_unread_count(self, db: Session, current_user: User) -> int:
        return self.repo.count_unread(db, current_user.id)

    def mark_as_read(
        self, db: Session, notification_id: int, current_user: User
    ) -> Notification:
        notif = self.repo.get(db, notification_id)
        if not notif:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification not found",
            )
        if notif.user_id != current_user.id and not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot access or modify notifications belonging to other users",
            )
        updated = self.repo.mark_as_read(db, notification_id, notif.user_id)
        return updated or notif

    def mark_all_as_read(self, db: Session, current_user: User) -> int:
        return self.repo.mark_all_as_read(db, current_user.id)

    def broadcast_notification(
        self,
        db: Session,
        title: str,
        message: str,
        category: str,
        target_role: Optional[str],
        current_user: User,
    ) -> int:
        if not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR Admin or Super Admin can broadcast notifications",
            )
        # Fetch target users
        query = db.query(User).filter(User.is_active == True)
        if target_role:
            query = query.filter(User.roles.any(name=target_role.strip().upper()))
        users = query.all()

        count = 0
        for u in users:
            self.create_notification(
                db=db,
                user_id=u.id,
                title=title,
                message=message,
                category=category,
                priority="HIGH" if category == "ANNOUNCEMENT" else "NORMAL",
                reference_type="BROADCAST",
            )
            count += 1

        hr_audit_log_repository.log(
            db,
            entity_type="NOTIFICATION",
            entity_id=0,
            action="BROADCAST",
            actor_user_id=current_user.id,
            details=f"Broadcasted '{title}' to {count} users (target_role: {target_role or 'ALL'})",
        )
        return count


notification_service = NotificationService()
