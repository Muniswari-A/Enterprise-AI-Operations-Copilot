from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class DepartmentBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    code: Optional[str] = Field(None, min_length=2, max_length=50)
    description: Optional[str] = Field(None, max_length=255)
    head_id: Optional[int] = None
    is_active: bool = True


class DepartmentCreate(DepartmentBase):
    code: str = Field(..., min_length=2, max_length=50, description="Unique department code, e.g. ENG, HR, FIN")


class DepartmentUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    code: Optional[str] = Field(None, min_length=2, max_length=50)
    description: Optional[str] = Field(None, max_length=255)
    head_id: Optional[int] = None
    is_active: Optional[bool] = None


class DepartmentStatusUpdate(BaseModel):
    is_active: bool


class DepartmentRead(DepartmentBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
