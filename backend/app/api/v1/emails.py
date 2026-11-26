from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.api.deps import get_current_active_user, require_permissions
from app.models.user import User
from app.schemas.communication import (
    EmailTemplateRead,
    EmailTemplateCreate,
    EmailTemplateUpdate,
    EmailGenerateRequest,
    EmailDraftCreate,
    EmailDraftUpdate,
    EmailDraftRead,
    EmailDraftSendConfirm,
)
from app.services.email_service import email_service

router = APIRouter(prefix="/emails", tags=["Email & Communication Management"])


# ============================================================================
# 1. EMAIL TEMPLATES
# ============================================================================

@router.get("/templates", response_model=List[EmailTemplateRead])
def list_email_templates(
    category: Optional[str] = Query(None, description="Filter by category"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    List all available email templates (leave, resignation, meetings, announcements, etc.).
    """
    return email_service.list_templates(
        db, category=category, is_active=is_active, skip=skip, limit=limit
    )


@router.post(
    "/templates",
    response_model=EmailTemplateRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permissions(["communication.emails.manage"]))],
)
def create_email_template(
    template_in: EmailTemplateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Create a new organizational email template. Requires HR Admin or Super Admin.
    """
    return email_service.create_template(db, template_in, current_user)


@router.get("/templates/{template_id}", response_model=EmailTemplateRead)
def get_email_template(
    template_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Retrieve details of a specific email template.
    """
    return email_service.get_template(db, template_id)


@router.put(
    "/templates/{template_id}",
    response_model=EmailTemplateRead,
    dependencies=[Depends(require_permissions(["communication.emails.manage"]))],
)
def update_email_template(
    template_id: int,
    template_in: EmailTemplateUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Update an existing email template. Requires HR Admin or Super Admin.
    """
    return email_service.update_template(db, template_id, template_in, current_user)


# ============================================================================
# 2. EMAIL DRAFTS & WORKFLOW
# ============================================================================

@router.post(
    "/generate",
    response_model=EmailDraftRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permissions(["communication.emails.draft"]))],
)
def generate_email_draft(
    request: EmailGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Generate a professional email draft from a configurable template with variable substitution.
    """
    return email_service.generate_draft_from_template(db, request, current_user)


@router.post(
    "/drafts",
    response_model=EmailDraftRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permissions(["communication.emails.draft"]))],
)
def create_custom_email_draft(
    draft_in: EmailDraftCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Create a custom email draft from scratch.
    """
    return email_service.create_custom_draft(db, draft_in, current_user)


@router.get(
    "/drafts",
    response_model=List[EmailDraftRead],
    dependencies=[Depends(require_permissions(["communication.emails.draft"]))],
)
def list_email_drafts(
    status: Optional[str] = Query(None, description="Filter by status (DRAFT, SENT, FAILED, etc.)"),
    all_users: bool = Query(False, description="View drafts across all users (HR/Admin only)"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    List email drafts. Employees see their own drafts; HR Admin / Super Admin can view all drafts.
    """
    return email_service.list_drafts(
        db, current_user, status_filter=status, all_users=all_users, skip=skip, limit=limit
    )


@router.get(
    "/drafts/{draft_id}",
    response_model=EmailDraftRead,
    dependencies=[Depends(require_permissions(["communication.emails.draft"]))],
)
def get_email_draft_preview(
    draft_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Preview or inspect email draft details before sending.
    """
    return email_service.get_draft(db, draft_id, current_user)


@router.put(
    "/drafts/{draft_id}",
    response_model=EmailDraftRead,
    dependencies=[Depends(require_permissions(["communication.emails.draft"]))],
)
def edit_email_draft(
    draft_id: int,
    draft_in: EmailDraftUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Edit draft recipients, subject, or body before sending. Cannot edit already sent emails.
    """
    return email_service.update_draft(db, draft_id, draft_in, current_user)


@router.delete(
    "/drafts/{draft_id}",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permissions(["communication.emails.draft"]))],
)
def delete_email_draft(
    draft_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Delete an unsent email draft.
    """
    email_service.delete_draft(db, draft_id, current_user)
    return {"detail": f"Draft #{draft_id} deleted successfully"}


@router.post(
    "/drafts/{draft_id}/send",
    response_model=EmailDraftRead,
    dependencies=[Depends(require_permissions(["communication.emails.send"]))],
)
def send_email_draft(
    draft_id: int,
    confirm: EmailDraftSendConfirm,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Explicitly confirm and dispatch an email draft via SMTP (or safe TEST_MODE).
    Explicit user confirmation (confirm_send: true) is strictly required.
    """
    return email_service.send_email_draft(db, draft_id, confirm, current_user)
