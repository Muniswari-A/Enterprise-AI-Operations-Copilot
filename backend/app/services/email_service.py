import smtplib
import re
from email.message import EmailMessage
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Union
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.employee import Employee
from app.models.communication import EmailTemplate, EmailDraft
from app.schemas.communication import (
    EmailTemplateCreate,
    EmailTemplateUpdate,
    EmailGenerateRequest,
    EmailDraftCreate,
    EmailDraftUpdate,
    EmailDraftSendConfirm,
)
from app.repositories.communication_repository import (
    email_template_repository,
    email_draft_repository,
)
from app.repositories.employee_repository import employee_repository
from app.repositories.hr_repository import hr_audit_log_repository
from app.core.config import get_settings
from app.core.roles_data import (
    ROLE_SUPER_ADMIN,
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_EMPLOYEE,
)


def _get_user_roles(user: User) -> set[str]:
    return {role.name for role in user.roles}


def _is_admin_or_hr(user: User) -> bool:
    roles = _get_user_roles(user)
    return ROLE_SUPER_ADMIN in roles or ROLE_HR_ADMIN in roles


# ============================================================================
# PRE-SEEDED SYSTEM TEMPLATES
# ============================================================================

DEFAULT_TEMPLATES: List[Dict[str, Any]] = [
    {
        "name": "Leave Application",
        "code": "LEAVE_APPLICATION",
        "category": "LEAVE",
        "subject_template": "Leave Application - {employee_name} ({leave_type})",
        "body_template": (
            "Dear {manager_name},\n\n"
            "I would like to request {days_count} day(s) of {leave_type} leave from {start_date} to {end_date}.\n\n"
            "Reason for leave: {reason}\n\n"
            "I will ensure pending tasks are handed over or covered prior to my leave.\n\n"
            "Best regards,\n"
            "{employee_name}\n"
            "{designation}"
        ),
        "description": "Standard template for employee leave application",
    },
    {
        "name": "Leave Request Decision",
        "code": "LEAVE_DECISION",
        "category": "LEAVE",
        "subject_template": "Leave Request {decision_status} - {leave_type} ({start_date} to {end_date})",
        "body_template": (
            "Dear {employee_name},\n\n"
            "Your leave application for {days_count} day(s) from {start_date} to {end_date} has been {decision_status}.\n"
            "{remarks_block}\n\n"
            "If you have any questions, please contact your reporting manager or HR Operations.\n\n"
            "Sincerely,\n"
            "{manager_name}\n"
            "HR Operations Team"
        ),
        "description": "Notification template for manager leave approval or rejection",
    },
    {
        "name": "Formal Resignation Notice",
        "code": "RESIGNATION_NOTICE",
        "category": "RESIGNATION",
        "subject_template": "Formal Resignation Notice - {employee_name} ({employee_code})",
        "body_template": (
            "Dear {manager_name} and HR Management,\n\n"
            "Please accept this letter as formal notification that I am resigning from my position as {designation}.\n"
            "My proposed last working day will be {proposed_last_working_day}.\n\n"
            "Reason: {reason}\n\n"
            "I appreciate the opportunities provided during my tenure and will assist with a smooth transition.\n\n"
            "Sincerely,\n"
            "{employee_name}\n"
            "Employee Code: {employee_code}"
        ),
        "description": "Template for submitting an employee resignation notice",
    },
    {
        "name": "Resignation Review Decision",
        "code": "RESIGNATION_DECISION",
        "category": "RESIGNATION",
        "subject_template": "Resignation Status Update - {employee_name} ({decision_status})",
        "body_template": (
            "Dear {employee_name},\n\n"
            "This communication confirms that your resignation request has been {decision_status}.\n"
            "Confirmed last working day: {confirmed_last_working_day}.\n"
            "{feedback_block}\n\n"
            "Please coordinate with the HR Operations team for asset handover and exit clearance.\n\n"
            "Regards,\n"
            "HR Operations & People Management"
        ),
        "description": "Official confirmation of resignation review decision",
    },
    {
        "name": "Permission & Time-Off Request",
        "code": "PERMISSION_REQUEST",
        "category": "PERMISSION",
        "subject_template": "Permission Request: {permission_type} - {employee_name} ({request_date})",
        "body_template": (
            "Dear {manager_name},\n\n"
            "I am requesting permission for {permission_type} on {request_date} between {start_time} and {end_time}.\n\n"
            "Reason: {reason}\n\n"
            "I will ensure all urgent responsibilities are handled.\n\n"
            "Thank you,\n"
            "{employee_name}"
        ),
        "description": "Short-duration permission or time-off request template",
    },
    {
        "name": "Meeting Invitation",
        "code": "MEETING_INVITATION",
        "category": "MEETING",
        "subject_template": "Meeting Invitation: {meeting_title} ({meeting_date})",
        "body_template": (
            "Dear Team / {attendee_name},\n\n"
            "You are invited to the following scheduled meeting:\n\n"
            "Topic: {meeting_title}\n"
            "Date: {meeting_date}\n"
            "Time: {meeting_time}\n"
            "Location / Link: {meeting_location}\n\n"
            "Agenda:\n"
            "{meeting_agenda}\n\n"
            "Please confirm your attendance.\n\n"
            "Best regards,\n"
            "{organizer_name}"
        ),
        "description": "Professional team or client meeting invitation",
    },
    {
        "name": "Company HR Announcement",
        "code": "HR_ANNOUNCEMENT",
        "category": "HR",
        "subject_template": "Company Announcement: {announcement_title}",
        "body_template": (
            "Dear Colleagues,\n\n"
            "We would like to share the following important announcement:\n\n"
            "{announcement_body}\n\n"
            "Please reach out to the HR Operations department if you have any questions.\n\n"
            "Warm regards,\n"
            "HR Operations Team\n"
            "Enterprise Operations Management"
        ),
        "description": "Official company-wide or department HR announcement",
    },
    {
        "name": "General Business Correspondence",
        "code": "GENERAL_BUSINESS",
        "category": "GENERAL",
        "subject_template": "{subject}",
        "body_template": (
            "Dear {recipient_name},\n\n"
            "{message_body}\n\n"
            "Sincerely,\n"
            "{sender_name}\n"
            "{sender_designation}"
        ),
        "description": "Generic business communication template",
    },
]


def _substitute_placeholders(template_text: str, variables: Dict[str, Any]) -> str:
    result = template_text
    for key, val in variables.items():
        placeholder = f"{{{key}}}"
        result = result.replace(placeholder, str(val))
    return result


class EmailService:
    def __init__(self):
        self.template_repo = email_template_repository
        self.draft_repo = email_draft_repository
        self.emp_repo = employee_repository

    # ------------------------------------------------------------------------
    # 1. Template Management
    # ------------------------------------------------------------------------

    def seed_default_templates(self, db: Session) -> int:
        seeded = 0
        for tpl in DEFAULT_TEMPLATES:
            existing = self.template_repo.get_by_code(db, tpl["code"])
            if not existing:
                self.template_repo.create(db, tpl)
                seeded += 1
        return seeded

    def list_templates(
        self,
        db: Session,
        category: Optional[str] = None,
        is_active: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[EmailTemplate]:
        # Ensure default templates exist
        self.seed_default_templates(db)
        return self.template_repo.list_templates(
            db, category=category, is_active=is_active, skip=skip, limit=limit
        )

    def get_template(self, db: Session, template_id: int) -> EmailTemplate:
        tpl = self.template_repo.get(db, template_id)
        if not tpl:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Email template not found",
            )
        return tpl

    def create_template(
        self, db: Session, data: EmailTemplateCreate, current_user: User
    ) -> EmailTemplate:
        if not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR Admin or Super Admin can create email templates",
            )
        if self.template_repo.get_by_code(db, data.code):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Email template with code '{data.code}' already exists",
            )
        created = self.template_repo.create(db, data.model_dump())
        hr_audit_log_repository.log(
            db,
            entity_type="EMAIL_TEMPLATE",
            entity_id=created.id,
            action="CREATE",
            actor_user_id=current_user.id,
            details=f"Created email template '{created.name}' ({created.code})",
        )
        return created

    def update_template(
        self,
        db: Session,
        template_id: int,
        data: EmailTemplateUpdate,
        current_user: User,
    ) -> EmailTemplate:
        if not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR Admin or Super Admin can update email templates",
            )
        tpl = self.get_template(db, template_id)
        update_data = data.model_dump(exclude_unset=True)
        updated = self.template_repo.update(db, tpl, update_data)
        hr_audit_log_repository.log(
            db,
            entity_type="EMAIL_TEMPLATE",
            entity_id=updated.id,
            action="UPDATE",
            actor_user_id=current_user.id,
            details=f"Updated email template '{updated.name}' ({updated.code})",
        )
        return updated

    # ------------------------------------------------------------------------
    # 2. Email Draft Generation & Creation
    # ------------------------------------------------------------------------

    def generate_draft_from_template(
        self, db: Session, req: EmailGenerateRequest, current_user: User
    ) -> EmailDraft:
        self.seed_default_templates(db)
        tpl = self.template_repo.get_by_code(db, req.template_code)
        if not tpl or not tpl.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Active email template with code '{req.template_code}' not found",
            )

        caller_emp = self.emp_repo.get_by_user_id(db, current_user.id)
        
        # Merge default caller context variables if not provided
        merged_vars = dict(req.template_vars)
        if caller_emp:
            merged_vars.setdefault("employee_name", caller_emp.full_name)
            merged_vars.setdefault("employee_code", caller_emp.employee_code)
            merged_vars.setdefault("designation", caller_emp.designation or "Employee")
            merged_vars.setdefault("sender_name", caller_emp.full_name)
            merged_vars.setdefault("sender_designation", caller_emp.designation or "Staff")

        subject = _substitute_placeholders(tpl.subject_template, merged_vars)
        body = _substitute_placeholders(tpl.body_template, merged_vars)

        draft_data = {
            "sender_user_id": current_user.id,
            "employee_id": caller_emp.id if caller_emp else None,
            "template_id": tpl.id,
            "recipient_to": req.recipient_to,
            "recipient_cc": req.recipient_cc,
            "recipient_bcc": req.recipient_bcc,
            "subject": subject,
            "body": body,
            "is_html": req.is_html,
            "status": "DRAFT",
        }
        draft = self.draft_repo.create(db, draft_data)
        hr_audit_log_repository.log(
            db,
            entity_type="EMAIL_DRAFT",
            entity_id=draft.id,
            action="GENERATED",
            actor_user_id=current_user.id,
            details=f"Generated email draft #{draft.id} from template '{tpl.code}'",
        )
        return draft

    def create_custom_draft(
        self, db: Session, data: EmailDraftCreate, current_user: User
    ) -> EmailDraft:
        caller_emp = self.emp_repo.get_by_user_id(db, current_user.id)
        draft_data = {
            "sender_user_id": current_user.id,
            "employee_id": caller_emp.id if caller_emp else None,
            "template_id": data.template_id,
            "recipient_to": data.recipient_to,
            "recipient_cc": data.recipient_cc,
            "recipient_bcc": data.recipient_bcc,
            "subject": data.subject,
            "body": data.body,
            "is_html": data.is_html,
            "status": "DRAFT",
        }
        draft = self.draft_repo.create(db, draft_data)
        hr_audit_log_repository.log(
            db,
            entity_type="EMAIL_DRAFT",
            entity_id=draft.id,
            action="CREATED",
            actor_user_id=current_user.id,
            details=f"Created custom email draft #{draft.id} with subject '{draft.subject[:30]}'",
        )
        return draft

    def list_drafts(
        self,
        db: Session,
        current_user: User,
        status_filter: Optional[str] = None,
        all_users: bool = False,
        skip: int = 0,
        limit: int = 50,
    ) -> List[EmailDraft]:
        if all_users:
            if not _is_admin_or_hr(current_user):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only HR Admin or Super Admin can view all drafts",
                )
            sender_id = None
        else:
            sender_id = current_user.id

        return self.draft_repo.list_drafts(
            db, sender_user_id=sender_id, status=status_filter, skip=skip, limit=limit
        )

    def get_draft(
        self, db: Session, draft_id: int, current_user: User
    ) -> EmailDraft:
        draft = self.draft_repo.get_with_relations(db, draft_id)
        if not draft:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Email draft not found",
            )
        # Data isolation: only sender or HR Admin/Super Admin can access
        if draft.sender_user_id != current_user.id and not _is_admin_or_hr(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: cannot view drafts belonging to other employees",
            )
        return draft

    def update_draft(
        self,
        db: Session,
        draft_id: int,
        data: EmailDraftUpdate,
        current_user: User,
    ) -> EmailDraft:
        draft = self.get_draft(db, draft_id, current_user)
        if draft.status == "SENT":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot edit an email that has already been SENT",
            )

        update_dict = data.model_dump(exclude_unset=True)
        updated = self.draft_repo.update(db, draft, update_dict)
        hr_audit_log_repository.log(
            db,
            entity_type="EMAIL_DRAFT",
            entity_id=updated.id,
            action="UPDATED",
            actor_user_id=current_user.id,
            details=f"Edited draft #{updated.id}",
        )
        return updated

    def delete_draft(
        self, db: Session, draft_id: int, current_user: User
    ) -> bool:
        draft = self.get_draft(db, draft_id, current_user)
        if draft.status == "SENT":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete an email that has already been dispatched",
            )
        success = self.draft_repo.delete(db, draft_id)
        hr_audit_log_repository.log(
            db,
            entity_type="EMAIL_DRAFT",
            entity_id=draft_id,
            action="DELETED",
            actor_user_id=current_user.id,
            details=f"Deleted draft #{draft_id}",
        )
        return success

    # ------------------------------------------------------------------------
    # 3. Explicit Send Confirmation & SMTP Integration
    # ------------------------------------------------------------------------

    def send_email_draft(
        self,
        db: Session,
        draft_id: int,
        confirmation: EmailDraftSendConfirm,
        current_user: User,
    ) -> EmailDraft:
        draft = self.get_draft(db, draft_id, current_user)

        # 1. Enforce explicit confirmation rule
        if not confirmation.confirm_send:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Explicit send confirmation is required to deliver emails. Set confirm_send=true.",
            )

        # 2. Status verification
        if draft.status == "SENT":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This email has already been sent and cannot be dispatched again.",
            )

        settings = get_settings()

        # 3. Dispatch Transport
        if settings.SMTP_TEST_MODE:
            # Simulated safe development transport: records success without exposing network/credentials
            now_utc = datetime.now(timezone.utc)
            self.draft_repo.update(
                db,
                draft,
                {
                    "status": "SENT",
                    "sent_at": now_utc,
                    "delivery_error": None,
                },
            )
            hr_audit_log_repository.log(
                db,
                entity_type="EMAIL_DRAFT",
                entity_id=draft.id,
                action="SENT_SIMULATED",
                actor_user_id=current_user.id,
                details=f"Email #{draft.id} successfully dispatched in TEST_MODE to '{draft.recipient_to}'",
            )
            return draft

        # Live SMTP Transport Mode
        try:
            msg = EmailMessage()
            msg["Subject"] = draft.subject
            msg["From"] = f"{settings.EMAILS_FROM_NAME} <{settings.EMAILS_FROM_EMAIL}>"
            msg["To"] = draft.recipient_to
            if draft.recipient_cc:
                msg["Cc"] = draft.recipient_cc
            if draft.recipient_bcc:
                msg["Bcc"] = draft.recipient_bcc

            if draft.is_html:
                msg.set_content(draft.body, subtype="html")
            else:
                msg.set_content(draft.body)

            all_recipients = [r.strip() for r in draft.recipient_to.split(",") if r.strip()]
            if draft.recipient_cc:
                all_recipients.extend([r.strip() for r in draft.recipient_cc.split(",") if r.strip()])
            if draft.recipient_bcc:
                all_recipients.extend([r.strip() for r in draft.recipient_bcc.split(",") if r.strip()])

            if settings.SMTP_SSL:
                server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
            else:
                server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
                if settings.SMTP_TLS:
                    server.starttls()

            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)

            server.send_message(msg, to_addrs=all_recipients)
            server.quit()

            now_utc = datetime.now(timezone.utc)
            self.draft_repo.update(
                db,
                draft,
                {
                    "status": "SENT",
                    "sent_at": now_utc,
                    "delivery_error": None,
                },
            )
            hr_audit_log_repository.log(
                db,
                entity_type="EMAIL_DRAFT",
                entity_id=draft.id,
                action="SENT_SMTP",
                actor_user_id=current_user.id,
                details=f"Email #{draft.id} delivered via live SMTP to '{draft.recipient_to}'",
            )
            return draft

        except Exception as exc:
            err_msg = f"SMTP Delivery Failed: {str(exc)}"
            self.draft_repo.update(
                db,
                draft,
                {
                    "status": "FAILED",
                    "delivery_error": err_msg,
                },
            )
            hr_audit_log_repository.log(
                db,
                entity_type="EMAIL_DRAFT",
                entity_id=draft.id,
                action="DELIVERY_FAILED",
                actor_user_id=current_user.id,
                details=f"Email delivery failed for #{draft.id}: {err_msg}",
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to deliver email through SMTP server: {str(exc)}",
            )


email_service = EmailService()
