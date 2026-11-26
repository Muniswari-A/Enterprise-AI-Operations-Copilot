from datetime import datetime
from typing import Optional, List
from sqlalchemy import (
    String,
    Text,
    Boolean,
    ForeignKey,
    DateTime,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class EmailTemplate(Base, TimestampMixin):
    __tablename__ = "email_templates"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)  # LEAVE, RESIGNATION, PERMISSION, MEETING, HR, GENERAL
    subject_template: Mapped[str] = mapped_column(String(255), nullable=False)
    body_template: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    drafts: Mapped[List["EmailDraft"]] = relationship("EmailDraft", back_populates="template")

    def __repr__(self) -> str:
        return f"<EmailTemplate(code='{self.code}', name='{self.name}')>"


class EmailDraft(Base, TimestampMixin):
    __tablename__ = "email_drafts"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    sender_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True
    )
    template_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("email_templates.id", ondelete="SET NULL"), nullable=True, index=True
    )
    
    # Comma-separated or JSON string of validated email addresses
    recipient_to: Mapped[str] = mapped_column(Text, nullable=False)
    recipient_cc: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recipient_bcc: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_html: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Status: DRAFT, PENDING_CONFIRMATION, SENT, FAILED, CANCELLED
    status: Mapped[str] = mapped_column(String(32), default="DRAFT", index=True, nullable=False)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivery_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    sender: Mapped["User"] = relationship("User", foreign_keys=[sender_user_id])
    employee: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[employee_id])
    template: Mapped[Optional["EmailTemplate"]] = relationship("EmailTemplate", back_populates="drafts")

    def __repr__(self) -> str:
        return f"<EmailDraft(id={self.id}, subject='{self.subject[:20]}', status='{self.status}')>"


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(64), index=True, default="GENERAL", nullable=False)  # LEAVE, RESIGNATION, ANNOUNCEMENT, GENERAL, SYSTEM
    priority: Mapped[str] = mapped_column(String(32), default="NORMAL", nullable=False)  # LOW, NORMAL, HIGH, URGENT
    
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    reference_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    reference_id: Mapped[Optional[int]] = mapped_column(nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationship
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])

    def __repr__(self) -> str:
        return f"<Notification(id={self.id}, user_id={self.user_id}, title='{self.title[:20]}', is_read={self.is_read})>"
