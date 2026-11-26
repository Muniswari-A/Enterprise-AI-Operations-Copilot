from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import select, update, func, desc

from app.models.communication import EmailTemplate, EmailDraft, Notification


# ============================================================================
# 1. EMAIL TEMPLATE REPOSITORY
# ============================================================================

class EmailTemplateRepository:
    def get(self, db: Session, template_id: int) -> Optional[EmailTemplate]:
        return db.get(EmailTemplate, template_id)

    def get_by_code(self, db: Session, code: str) -> Optional[EmailTemplate]:
        stmt = select(EmailTemplate).where(EmailTemplate.code == code.strip().upper())
        return db.execute(stmt).scalars().first()

    def list_templates(
        self,
        db: Session,
        category: Optional[str] = None,
        is_active: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[EmailTemplate]:
        stmt = select(EmailTemplate)
        if category:
            stmt = stmt.where(EmailTemplate.category == category.strip().upper())
        if is_active is not None:
            stmt = stmt.where(EmailTemplate.is_active == is_active)
        stmt = stmt.order_by(EmailTemplate.id.asc()).offset(skip).limit(limit)
        return list(db.execute(stmt).scalars().all())

    def create(self, db: Session, template_data: Dict[str, Any]) -> EmailTemplate:
        template = EmailTemplate(**template_data)
        db.add(template)
        db.commit()
        db.refresh(template)
        return template

    def update(
        self, db: Session, db_obj: EmailTemplate, obj_in: Dict[str, Any]
    ) -> EmailTemplate:
        for field, value in obj_in.items():
            if hasattr(db_obj, field):
                setattr(db_obj, field, value)
        db.commit()
        db.refresh(db_obj)
        return db_obj


# ============================================================================
# 2. EMAIL DRAFT REPOSITORY
# ============================================================================

class EmailDraftRepository:
    def get(self, db: Session, draft_id: int) -> Optional[EmailDraft]:
        return db.get(EmailDraft, draft_id)

    def get_with_relations(self, db: Session, draft_id: int) -> Optional[EmailDraft]:
        stmt = (
            select(EmailDraft)
            .options(
                joinedload(EmailDraft.sender),
                joinedload(EmailDraft.employee),
                joinedload(EmailDraft.template),
            )
            .where(EmailDraft.id == draft_id)
        )
        return db.execute(stmt).scalars().first()

    def list_drafts(
        self,
        db: Session,
        sender_user_id: Optional[int] = None,
        status: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[EmailDraft]:
        stmt = select(EmailDraft)
        if sender_user_id is not None:
            stmt = stmt.where(EmailDraft.sender_user_id == sender_user_id)
        if status:
            stmt = stmt.where(EmailDraft.status == status.strip().upper())
        stmt = stmt.order_by(desc(EmailDraft.created_at)).offset(skip).limit(limit)
        return list(db.execute(stmt).scalars().all())

    def create(self, db: Session, draft_data: Dict[str, Any]) -> EmailDraft:
        draft = EmailDraft(**draft_data)
        db.add(draft)
        db.commit()
        db.refresh(draft)
        return draft

    def update(
        self, db: Session, db_obj: EmailDraft, obj_in: Dict[str, Any]
    ) -> EmailDraft:
        for field, value in obj_in.items():
            if hasattr(db_obj, field):
                setattr(db_obj, field, value)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def delete(self, db: Session, draft_id: int) -> bool:
        draft = db.get(EmailDraft, draft_id)
        if not draft:
            return False
        db.delete(draft)
        db.commit()
        return True


# ============================================================================
# 3. NOTIFICATION REPOSITORY
# ============================================================================

class NotificationRepository:
    def get(self, db: Session, notification_id: int) -> Optional[Notification]:
        return db.get(Notification, notification_id)

    def create(self, db: Session, notif_data: Dict[str, Any]) -> Notification:
        notif = Notification(**notif_data)
        db.add(notif)
        db.commit()
        db.refresh(notif)
        return notif

    def list_for_user(
        self,
        db: Session,
        user_id: int,
        is_read: Optional[bool] = None,
        category: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Notification]:
        stmt = select(Notification).where(Notification.user_id == user_id)
        if is_read is not None:
            stmt = stmt.where(Notification.is_read == is_read)
        if category:
            stmt = stmt.where(Notification.category == category.strip().upper())
        stmt = stmt.order_by(desc(Notification.created_at)).offset(skip).limit(limit)
        return list(db.execute(stmt).scalars().all())

    def count_unread(self, db: Session, user_id: int) -> int:
        stmt = (
            select(func.count(Notification.id))
            .where(Notification.user_id == user_id, Notification.is_read == False)
        )
        return db.execute(stmt).scalar() or 0

    def mark_as_read(self, db: Session, notification_id: int, user_id: int) -> Optional[Notification]:
        notif = db.get(Notification, notification_id)
        if not notif or notif.user_id != user_id:
            return None
        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notif)
        return notif

    def mark_all_as_read(self, db: Session, user_id: int) -> int:
        now_utc = datetime.now(timezone.utc)
        stmt = (
            update(Notification)
            .where(Notification.user_id == user_id, Notification.is_read == False)
            .values(is_read=True, read_at=now_utc)
        )
        res = db.execute(stmt)
        db.commit()
        return res.rowcount


email_template_repository = EmailTemplateRepository()
email_draft_repository = EmailDraftRepository()
notification_repository = NotificationRepository()
