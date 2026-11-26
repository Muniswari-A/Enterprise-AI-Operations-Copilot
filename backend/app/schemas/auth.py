from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.employee import EmployeeRead


class RegisterRequest(BaseModel):
    email: str = Field(..., max_length=255, description="Corporate email address")
    password: str = Field(..., min_length=8, max_length=128, description="Account password")


class LoginRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str = Field(..., max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


class MessageResponse(BaseModel):
    message: str


class UserMeResponse(BaseModel):
    id: int
    email: str
    is_active: bool
    is_verified: bool
    roles: List[str] = []
    permissions: List[str] = []
    created_at: datetime
    employee: Optional[EmployeeRead] = None

    model_config = ConfigDict(from_attributes=True)
