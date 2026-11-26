import re
from datetime import datetime
from typing import Optional, List, Dict, Any, Union
from pydantic import BaseModel, Field, ConfigDict, field_validator


EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")


def validate_email_address(email: str) -> str:
    cleaned = email.strip()
    if not EMAIL_REGEX.match(cleaned):
        raise ValueError(f"Invalid email address: '{cleaned}'")
    return cleaned


def normalize_email_list(v: Union[str, List[str], None]) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, str):
        emails = [e.strip() for e in v.split(",") if e.strip()]
    elif isinstance(v, list):
        emails = [str(e).strip() for e in v if str(e).strip()]
    else:
        raise ValueError("Must be a string of comma-separated emails or a list of emails")

    if not emails:
        return None

    validated = [validate_email_address(e) for e in emails]
    return ", ".join(validated)


# ============================================================================
# 1. EMAIL TEMPLATE SCHEMAS
# ============================================================================

class EmailTemplateBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    code: str = Field(..., min_length=2, max_length=64)
    category: str = Field(..., min_length=2, max_length=64)
    subject_template: str = Field(..., min_length=3, max_length=255)
    body_template: str = Field(..., min_length=5)
    description: Optional[str] = Field(None, max_length=255)
    is_active: bool = True


class EmailTemplateCreate(EmailTemplateBase):
    pass


class EmailTemplateUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    category: Optional[str] = Field(None, min_length=2, max_length=64)
    subject_template: Optional[str] = Field(None, min_length=3, max_length=255)
    body_template: Optional[str] = Field(None, min_length=5)
    description: Optional[str] = Field(None, max_length=255)
    is_active: Optional[bool] = None


class EmailTemplateRead(EmailTemplateBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# 2. EMAIL DRAFT & GENERATION SCHEMAS
# ============================================================================

class EmailGenerateRequest(BaseModel):
    template_code: str = Field(..., description="Template code, e.g. LEAVE_APPLICATION, RESIGNATION_NOTICE, etc.")
    recipient_to: Union[str, List[str]] = Field(..., description="Recipient email address or list of addresses")
    recipient_cc: Optional[Union[str, List[str]]] = None
    recipient_bcc: Optional[Union[str, List[str]]] = None
    template_vars: Dict[str, Any] = Field(default_factory=dict, description="Variables for template placeholder substitution")
    is_html: bool = False

    @field_validator("recipient_to")
    @classmethod
    def validate_to(cls, v):
        res = normalize_email_list(v)
        if not res:
            raise ValueError("recipient_to must contain at least one valid email address")
        return res

    @field_validator("recipient_cc", "recipient_bcc")
    @classmethod
    def validate_optional_emails(cls, v):
        return normalize_email_list(v)


class EmailDraftCreate(BaseModel):
    template_id: Optional[int] = None
    recipient_to: Union[str, List[str]]
    recipient_cc: Optional[Union[str, List[str]]] = None
    recipient_bcc: Optional[Union[str, List[str]]] = None
    subject: str = Field(..., min_length=1, max_length=255)
    body: str = Field(..., min_length=1)
    is_html: bool = False

    @field_validator("recipient_to")
    @classmethod
    def validate_to(cls, v):
        res = normalize_email_list(v)
        if not res:
            raise ValueError("recipient_to must contain at least one valid email address")
        return res

    @field_validator("recipient_cc", "recipient_bcc")
    @classmethod
    def validate_optional_emails(cls, v):
        return normalize_email_list(v)


class EmailDraftUpdate(BaseModel):
    recipient_to: Optional[Union[str, List[str]]] = None
    recipient_cc: Optional[Union[str, List[str]]] = None
    recipient_bcc: Optional[Union[str, List[str]]] = None
    subject: Optional[str] = Field(None, min_length=1, max_length=255)
    body: Optional[str] = Field(None, min_length=1)
    is_html: Optional[bool] = None

    @field_validator("recipient_to")
    @classmethod
    def validate_to(cls, v):
        if v is None:
            return None
        res = normalize_email_list(v)
        if not res:
            raise ValueError("recipient_to cannot be empty")
        return res

    @field_validator("recipient_cc", "recipient_bcc")
    @classmethod
    def validate_optional_emails(cls, v):
        return normalize_email_list(v)


class EmailDraftSendConfirm(BaseModel):
    confirm_send: bool = Field(
        ...,
        description="Explicit user confirmation required to trigger SMTP dispatch",
    )


class EmailDraftRead(BaseModel):
    id: int
    sender_user_id: int
    employee_id: Optional[int] = None
    template_id: Optional[int] = None
    recipient_to: str
    recipient_cc: Optional[str] = None
    recipient_bcc: Optional[str] = None
    subject: str
    body: str
    is_html: bool
    status: str
    sent_at: Optional[datetime] = None
    delivery_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# 3. NOTIFICATION SCHEMAS
# ============================================================================

class NotificationCreate(BaseModel):
    user_id: int
    title: str = Field(..., min_length=1, max_length=200)
    message: str = Field(..., min_length=1)
    category: str = Field(default="GENERAL", max_length=64)
    priority: str = Field(default="NORMAL", max_length=32)
    reference_type: Optional[str] = None
    reference_id: Optional[int] = None


class NotificationRead(BaseModel):
    id: int
    user_id: int
    title: str
    message: str
    category: str
    priority: str
    is_read: bool
    read_at: Optional[datetime] = None
    reference_type: Optional[str] = None
    reference_id: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationCount(BaseModel):
    unread_count: int
