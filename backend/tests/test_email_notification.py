"""
Phase 5 - Enterprise Email & Notification Management Test Suite.
Tests:
1. Email template seeding, retrieval, and administrative CRUD.
2. Email draft generation using templates with variable substitution.
3. Custom email draft creation, editing, and deletion before sending.
4. Email address syntax validation (single, multiple comma-separated, CC/BCC).
5. Explicit send confirmation requirement (confirm_send=True vs False).
6. SMTP test mode (safe simulated dispatch without real network/credentials).
7. SMTP failure handling (mock live failure, status=FAILED, delivery_error recorded).
8. Prevention of editing/deleting/re-sending already sent emails.
9. Notification CRUD, unread count, mark-as-read, and mark-all-read.
10. Broadcast notifications by HR Admin with role filtering.
11. Automatic notification triggers on HR operations (leave application, approval, resignation).
12. RBAC data isolation (drafts and notifications isolated to owner).
13. Persistent HRAuditLog verification for all communication events.
"""

from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch, MagicMock
import smtplib
import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.role import Role
from app.models.employee import Employee
from app.models.department import Department
from app.models.communication import EmailTemplate, EmailDraft, Notification
from app.models.hr import HRAuditLog, LeaveType
from app.schemas.communication import (
    EmailTemplateCreate,
    EmailTemplateUpdate,
    EmailGenerateRequest,
    EmailDraftCreate,
    EmailDraftUpdate,
    EmailDraftSendConfirm,
)
from app.schemas.hr import (
    LeaveTypeCreate,
    LeaveBalanceCreate,
    LeaveRequestCreate,
    LeaveRequestAction,
    ResignationSubmitRequest,
    ResignationReviewRequest,
)
from app.services.email_service import email_service
from app.services.notification_service import notification_service
from app.services.hr_service import leave_service, resignation_service
from app.core.roles_data import (
    ROLE_SUPER_ADMIN,
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_EMPLOYEE,
)
from app.core.config import get_settings


def _create_user(db: Session, email: str, role_name: str) -> User:
    role = db.query(Role).filter_by(name=role_name).first()
    if not role:
        role = Role(name=role_name, description=f"{role_name} role")
        db.add(role)
        db.flush()
    user = User(
        email=email,
        hashed_password="hashed_secure_password_123",
        is_active=True,
        is_verified=True,
    )
    user.roles.append(role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_employee(
    db: Session,
    user: User,
    emp_code: str,
    full_name: str,
    dept_id: int,
    manager_id: int = None,
) -> Employee:
    emp = Employee(
        user_id=user.id,
        employee_code=emp_code,
        full_name=full_name,
        department_id=dept_id,
        designation="Software Engineer",
        reporting_manager_id=manager_id,
        employment_status="ACTIVE",
        joining_date=date(2023, 1, 1),
    )
    db.add(emp)
    db.commit()
    db.refresh(emp)
    return emp


# ============================================================================
# 1. EMAIL TEMPLATES & SEEDING TESTS
# ============================================================================

def test_email_template_seeding_and_retrieval(db_session: Session):
    """Verify built-in templates are seeded correctly."""
    email_service.seed_default_templates(db_session)
    templates = email_service.list_templates(db_session)
    assert len(templates) >= 8

    codes = {t.code for t in templates}
    assert "LEAVE_APPLICATION" in codes
    assert "LEAVE_DECISION" in codes
    assert "RESIGNATION_NOTICE" in codes
    assert "RESIGNATION_DECISION" in codes
    assert "PERMISSION_REQUEST" in codes
    assert "MEETING_INVITATION" in codes
    assert "HR_ANNOUNCEMENT" in codes
    assert "GENERAL_BUSINESS" in codes


def test_email_template_crud_authorization(db_session: Session):
    """Verify only HR Admin can create and update templates."""
    hr_user = _create_user(db_session, "tpl_hr@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "tpl_emp@corp.com", ROLE_EMPLOYEE)

    # Employee cannot create template
    with pytest.raises(HTTPException) as exc:
        email_service.create_template(
            db_session,
            EmailTemplateCreate(
                name="Custom Policy",
                code="CUSTOM_POL",
                category="HR",
                subject_template="Policy: {title}",
                body_template="Dear team, policy update.",
            ),
            emp_user,
        )
    assert exc.value.status_code == 403

    # HR Admin creates template
    tpl = email_service.create_template(
        db_session,
        EmailTemplateCreate(
            name="Custom Policy",
            code="CUSTOM_POL",
            category="HR",
            subject_template="Policy: {title}",
            body_template="Dear team, policy update.",
        ),
        hr_user,
    )
    assert tpl.id is not None
    assert tpl.code == "CUSTOM_POL"

    # HR Admin updates template
    updated = email_service.update_template(
        db_session,
        tpl.id,
        EmailTemplateUpdate(subject_template="Updated Policy: {title}"),
        hr_user,
    )
    assert updated.subject_template == "Updated Policy: {title}"


# ============================================================================
# 2. EMAIL DRAFT GENERATION, EDITING & VALIDATION
# ============================================================================

def test_generate_email_draft_with_variable_substitution(db_session: Session):
    """Test generating a leave application draft from template with placeholder substitution."""
    dept = Department(name="Dev Dept", code="DEV", is_active=True)
    db_session.add(dept)
    db_session.commit()

    emp_user = _create_user(db_session, "draft_emp@corp.com", ROLE_EMPLOYEE)
    _create_employee(db_session, emp_user, "DEV_01", "Jane Doe", dept.id)

    draft = email_service.generate_draft_from_template(
        db_session,
        EmailGenerateRequest(
            template_code="LEAVE_APPLICATION",
            recipient_to="manager@corp.com",
            recipient_cc="hr@corp.com",
            template_vars={
                "manager_name": "Bob Manager",
                "days_count": 3,
                "leave_type": "Annual",
                "start_date": "2026-12-01",
                "end_date": "2026-12-03",
                "reason": "Family vacation",
            },
        ),
        emp_user,
    )

    assert draft.id is not None
    assert draft.status == "DRAFT"
    assert draft.recipient_to == "manager@corp.com"
    assert draft.recipient_cc == "hr@corp.com"
    assert "Jane Doe (Annual)" in draft.subject
    assert "Dear Bob Manager," in draft.body
    assert "3 day(s) of Annual leave" in draft.body
    assert "Family vacation" in draft.body


def test_custom_draft_creation_and_editing(db_session: Session):
    """Test custom email draft creation and editing before send."""
    emp_user = _create_user(db_session, "cust_emp@corp.com", ROLE_EMPLOYEE)

    draft = email_service.create_custom_draft(
        db_session,
        EmailDraftCreate(
            recipient_to="partner@external.com",
            subject="Quarterly Sync Meeting",
            body="Hello, let's schedule our quarterly sync.",
        ),
        emp_user,
    )
    assert draft.status == "DRAFT"
    assert draft.subject == "Quarterly Sync Meeting"

    # Edit draft
    edited = email_service.update_draft(
        db_session,
        draft.id,
        EmailDraftUpdate(
            subject="Updated Quarterly Sync Meeting - Agenda Attached",
            body="Hello, please review the attached agenda for our sync.",
        ),
        emp_user,
    )
    assert edited.subject == "Updated Quarterly Sync Meeting - Agenda Attached"
    assert "agenda for our sync" in edited.body


def test_email_address_syntax_validation():
    """Verify email address syntax validator rejects invalid formats."""
    # Invalid recipient_to
    with pytest.raises(ValueError):
        EmailDraftCreate(
            recipient_to="invalid-email-address",
            subject="Test",
            body="Body",
        )

    # Valid comma-separated recipients
    model = EmailDraftCreate(
        recipient_to="user1@corp.com, user2@corp.com",
        recipient_cc=["lead@corp.com"],
        subject="Test Valid",
        body="Body Valid",
    )
    assert "user1@corp.com" in model.recipient_to
    assert "user2@corp.com" in model.recipient_to


# ============================================================================
# 3. EXPLICIT SEND CONFIRMATION & SMTP MODES
# ============================================================================

def test_send_email_requires_explicit_confirmation(db_session: Session):
    """Test that send_email_draft rejects calls where confirm_send is False."""
    emp_user = _create_user(db_session, "conf_emp@corp.com", ROLE_EMPLOYEE)
    draft = email_service.create_custom_draft(
        db_session,
        EmailDraftCreate(
            recipient_to="client@corp.com",
            subject="Project Deliverables",
            body="Here are the deliverables.",
        ),
        emp_user,
    )

    # Attempting to send with confirm_send=False must fail
    with pytest.raises(HTTPException) as exc:
        email_service.send_email_draft(
            db_session,
            draft.id,
            EmailDraftSendConfirm(confirm_send=False),
            emp_user,
        )
    assert exc.value.status_code == 400
    assert "Explicit send confirmation is required" in exc.value.detail


def test_smtp_test_mode_simulation_success(db_session: Session):
    """Test that in SMTP_TEST_MODE=True, email delivery is safely simulated without network calls."""
    settings = get_settings()
    assert settings.SMTP_TEST_MODE is True  # Default test mode

    emp_user = _create_user(db_session, "test_smtp_emp@corp.com", ROLE_EMPLOYEE)
    draft = email_service.create_custom_draft(
        db_session,
        EmailDraftCreate(
            recipient_to="ops@corp.com",
            subject="Test Dispatch",
            body="Testing simulated dispatch.",
        ),
        emp_user,
    )

    sent = email_service.send_email_draft(
        db_session,
        draft.id,
        EmailDraftSendConfirm(confirm_send=True),
        emp_user,
    )
    assert sent.status == "SENT"
    assert sent.sent_at is not None
    assert sent.delivery_error is None

    # Cannot re-send an already sent email
    with pytest.raises(HTTPException) as exc:
        email_service.send_email_draft(
            db_session,
            draft.id,
            EmailDraftSendConfirm(confirm_send=True),
            emp_user,
        )
    assert exc.value.status_code == 400
    assert "already been sent" in exc.value.detail


def test_prevent_editing_or_deleting_sent_emails(db_session: Session):
    """Verify that a sent email cannot be edited or deleted."""
    emp_user = _create_user(db_session, "immutable_emp@corp.com", ROLE_EMPLOYEE)
    draft = email_service.create_custom_draft(
        db_session,
        EmailDraftCreate(
            recipient_to="legal@corp.com",
            subject="Final Agreement",
            body="Signed agreement.",
        ),
        emp_user,
    )
    # Send
    email_service.send_email_draft(
        db_session, draft.id, EmailDraftSendConfirm(confirm_send=True), emp_user
    )

    # Attempt edit
    with pytest.raises(HTTPException) as exc_edit:
        email_service.update_draft(
            db_session,
            draft.id,
            EmailDraftUpdate(subject="Tampered Agreement"),
            emp_user,
        )
    assert exc_edit.value.status_code == 400
    assert "Cannot edit an email that has already been SENT" in exc_edit.value.detail

    # Attempt delete
    with pytest.raises(HTTPException) as exc_del:
        email_service.delete_draft(db_session, draft.id, emp_user)
    assert exc_del.value.status_code == 400
    assert "Cannot delete an email that has already been dispatched" in exc_del.value.detail


def test_smtp_live_failure_handling(monkeypatch, db_session: Session):
    """Test live SMTP transport error handling when SMTP_TEST_MODE is disabled."""
    settings = get_settings()
    monkeypatch.setattr(settings, "SMTP_TEST_MODE", False)

    emp_user = _create_user(db_session, "smtp_fail_emp@corp.com", ROLE_EMPLOYEE)
    draft = email_service.create_custom_draft(
        db_session,
        EmailDraftCreate(
            recipient_to="remote@external.com",
            subject="Live Dispatch",
            body="Body for live server.",
        ),
        emp_user,
    )

    # Mock smtplib.SMTP to simulate connection refusal
    with patch("smtplib.SMTP") as mock_smtp:
        mock_smtp.side_effect = smtplib.SMTPConnectError(550, b"Cannot connect to SMTP server")

        with pytest.raises(HTTPException) as exc:
            email_service.send_email_draft(
                db_session,
                draft.id,
                EmailDraftSendConfirm(confirm_send=True),
                emp_user,
            )
        assert exc.value.status_code == 502

    # Check that draft status was updated to FAILED and error message recorded
    db_session.refresh(draft)
    assert draft.status == "FAILED"
    assert "Cannot connect to SMTP server" in draft.delivery_error


# ============================================================================
# 4. NOTIFICATION MANAGEMENT & BROADCAST TESTS
# ============================================================================

def test_notification_lifecycle_and_unread_count(db_session: Session):
    """Test notification creation, unread count, individual read, and mark all read."""
    emp_user = _create_user(db_session, "notif_emp@corp.com", ROLE_EMPLOYEE)

    # Create 3 notifications
    notification_service.create_notification(
        db_session, emp_user.id, "Welcome", "Welcome to company portal", "GENERAL"
    )
    notification_service.create_notification(
        db_session, emp_user.id, "Security Alert", "New login from unknown IP", "SYSTEM", "HIGH"
    )
    notification_service.create_notification(
        db_session, emp_user.id, "Policy Update", "Remote work policy updated", "ANNOUNCEMENT"
    )

    assert notification_service.get_unread_count(db_session, emp_user) == 3

    notifs = notification_service.list_user_notifications(db_session, emp_user)
    assert len(notifs) == 3

    # Mark first notification as read
    first_id = notifs[0].id
    marked = notification_service.mark_as_read(db_session, first_id, emp_user)
    assert marked.is_read is True
    assert marked.read_at is not None
    assert notification_service.get_unread_count(db_session, emp_user) == 2

    # Mark all remaining as read
    marked_count = notification_service.mark_all_as_read(db_session, emp_user)
    assert marked_count == 2
    assert notification_service.get_unread_count(db_session, emp_user) == 0


def test_broadcast_notification_authorization(db_session: Session):
    """Verify only HR Admin can broadcast notifications."""
    hr_user = _create_user(db_session, "bcast_hr@corp.com", ROLE_HR_ADMIN)
    emp_user1 = _create_user(db_session, "bcast_e1@corp.com", ROLE_EMPLOYEE)
    emp_user2 = _create_user(db_session, "bcast_e2@corp.com", ROLE_EMPLOYEE)

    # Employee cannot broadcast
    with pytest.raises(HTTPException) as exc:
        notification_service.broadcast_notification(
            db_session, "Holiday Notice", "Office closed on Friday", "ANNOUNCEMENT", None, emp_user1
        )
    assert exc.value.status_code == 403

    # HR Admin broadcasts
    count = notification_service.broadcast_notification(
        db_session, "Holiday Notice", "Office closed on Friday", "ANNOUNCEMENT", None, hr_user
    )
    assert count >= 3

    # Verify notifications arrived for users
    notifs1 = notification_service.list_user_notifications(db_session, emp_user1)
    assert any(n.title == "Holiday Notice" for n in notifs1)


# ============================================================================
# 5. AUTOMATIC NOTIFICATION HOOKS IN HR OPERATIONS
# ============================================================================

def test_auto_notification_on_leave_application_and_approval(db_session: Session):
    """
    Test that applying for leave sends notification to manager,
    and approving/rejecting leave sends notification to the employee.
    """
    hr_user = _create_user(db_session, "hr_notif_mgr@corp.com", ROLE_HR_ADMIN)
    mgr_user = _create_user(db_session, "mgr_notif_lead@corp.com", ROLE_MANAGER)
    emp_user = _create_user(db_session, "sub_notif_emp@corp.com", ROLE_EMPLOYEE)

    dept = Department(name="Ops Dept", code="OPS", is_active=True)
    db_session.add(dept)
    db_session.commit()

    mgr_emp = _create_employee(db_session, mgr_user, "OPS_M1", "Ops Manager", dept.id)
    sub_emp = _create_employee(db_session, emp_user, "OPS_E1", "Ops Engineer", dept.id, manager_id=mgr_emp.id)

    lt = leave_service.create_leave_type(
        db_session,
        LeaveTypeCreate(name="Annual Leave", code="ANN_NOTIF", default_days_per_year=10.0),
        hr_user,
    )
    leave_service.allocate_balance(
        db_session,
        LeaveBalanceCreate(employee_id=sub_emp.id, leave_type_id=lt.id, year=2026, allocated_days=10.0),
        hr_user,
    )

    # 1. Employee applies for leave
    req = leave_service.apply_leave(
        db_session,
        LeaveRequestCreate(
            leave_type_id=lt.id,
            start_date=date(2026, 11, 23),
            end_date=date(2026, 11, 25),
            reason="Personal travel",
        ),
        emp_user,
    )

    # Manager should receive notification
    mgr_notifs = notification_service.list_user_notifications(db_session, mgr_user)
    assert len(mgr_notifs) >= 1
    leave_notif = next(n for n in mgr_notifs if n.category == "LEAVE")
    assert "New Leave Request" in leave_notif.title
    assert "Ops Engineer" in leave_notif.message

    # 2. Manager approves leave
    leave_service.action_leave(
        db_session,
        req.id,
        LeaveRequestAction(status="APPROVED"),
        mgr_user,
    )

    # Employee should receive notification
    emp_notifs = notification_service.list_user_notifications(db_session, emp_user)
    assert len(emp_notifs) >= 1
    approval_notif = next(n for n in emp_notifs if n.category == "LEAVE")
    assert "Leave Request APPROVED" in approval_notif.title


def test_auto_notification_on_resignation_submission_and_decision(db_session: Session):
    """
    Test that submitting resignation notifies HR,
    and reviewing resignation notifies the employee.
    """
    hr_user = _create_user(db_session, "hr_res_notif@corp.com", ROLE_HR_ADMIN)
    emp_user = _create_user(db_session, "emp_res_notif@corp.com", ROLE_EMPLOYEE)

    dept = Department(name="Sales Dept", code="SLS", is_active=True)
    db_session.add(dept)
    db_session.commit()
    emp = _create_employee(db_session, emp_user, "SLS_01", "Sales Rep", dept.id)

    # 1. Employee submits resignation
    res = resignation_service.submit_resignation(
        db_session,
        ResignationSubmitRequest(
            proposed_last_working_day=date.today() + timedelta(days=30),
            reason="Relocating",
        ),
        emp_user,
    )

    # HR Admin receives notification
    hr_notifs = notification_service.list_user_notifications(db_session, hr_user)
    res_notif = next((n for n in hr_notifs if n.category == "RESIGNATION"), None)
    assert res_notif is not None
    assert "New Resignation Submitted" in res_notif.title

    # 2. HR approves resignation
    resignation_service.review_resignation(
        db_session,
        res.id,
        ResignationReviewRequest(
            status="APPROVED",
            confirmed_last_working_day=date.today() + timedelta(days=30),
            hr_feedback="Approved",
        ),
        hr_user,
    )

    # Employee receives notification
    emp_notifs = notification_service.list_user_notifications(db_session, emp_user)
    emp_res_notif = next((n for n in emp_notifs if n.category == "RESIGNATION"), None)
    assert emp_res_notif is not None
    assert "Resignation Request APPROVED" in emp_res_notif.title


# ============================================================================
# 6. RBAC & DATA ISOLATION TESTS
# ============================================================================

def test_draft_and_notification_data_isolation(db_session: Session):
    """Verify employees cannot view or manipulate other employees' drafts or notifications."""
    emp1 = _create_user(db_session, "iso_emp1@corp.com", ROLE_EMPLOYEE)
    emp2 = _create_user(db_session, "iso_emp2@corp.com", ROLE_EMPLOYEE)

    # Emp1 creates draft and receives notification
    draft1 = email_service.create_custom_draft(
        db_session,
        EmailDraftCreate(
            recipient_to="contact@corp.com",
            subject="Emp1 Secret Draft",
            body="Confidential notes.",
        ),
        emp1,
    )
    notif1 = notification_service.create_notification(
        db_session, emp1.id, "Emp1 Notice", "Confidential alert", "GENERAL"
    )

    # Emp2 tries to view Emp1's draft -> 403 Forbidden
    with pytest.raises(HTTPException) as exc_draft:
        email_service.get_draft(db_session, draft1.id, emp2)
    assert exc_draft.value.status_code == 403

    # Emp2 tries to mark Emp1's notification as read -> 403 Forbidden
    with pytest.raises(HTTPException) as exc_notif:
        notification_service.mark_as_read(db_session, notif1.id, emp2)
    assert exc_notif.value.status_code == 403


def test_audit_logs_recorded_for_email_events(db_session: Session):
    """Verify that HRAuditLog captures email generation, custom draft, and dispatch."""
    emp_user = _create_user(db_session, "audit_mail_emp@corp.com", ROLE_EMPLOYEE)

    draft = email_service.create_custom_draft(
        db_session,
        EmailDraftCreate(
            recipient_to="audit@corp.com",
            subject="Audit Email Subject",
            body="Audit test email body.",
        ),
        emp_user,
    )

    email_service.send_email_draft(
        db_session, draft.id, EmailDraftSendConfirm(confirm_send=True), emp_user
    )

    logs = (
        db_session.query(HRAuditLog)
        .filter_by(entity_type="EMAIL_DRAFT", entity_id=draft.id)
        .all()
    )
    assert len(logs) >= 2
    actions = {log.action for log in logs}
    assert "CREATED" in actions
    assert "SENT_SIMULATED" in actions
