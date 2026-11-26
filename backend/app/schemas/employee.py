from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.department import DepartmentRead


class EmployeeBase(BaseModel):
    employee_code: str = Field(..., min_length=2, max_length=50)
    user_id: int
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    full_name: Optional[str] = Field(None, max_length=150)
    work_email: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    department_id: Optional[int] = None
    designation: Optional[str] = Field(None, max_length=100)
    reporting_manager_id: Optional[int] = None
    employment_type: str = Field("FULL_TIME", max_length=50)
    joining_date: Optional[date] = None
    employment_status: str = Field("ACTIVE", max_length=50)


class EmployeeCreate(BaseModel):
    employee_code: str = Field(..., min_length=2, max_length=50)
    user_id: int
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    full_name: Optional[str] = Field(None, max_length=150)
    work_email: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    department_id: Optional[int] = None
    designation: Optional[str] = Field(None, max_length=100)
    reporting_manager_id: Optional[int] = None
    employment_type: str = Field("FULL_TIME", max_length=50)
    joining_date: Optional[date] = None
    employment_status: str = Field("ACTIVE", max_length=50)


class EmployeeUpdate(BaseModel):
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    full_name: Optional[str] = Field(None, max_length=150)
    work_email: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    department_id: Optional[int] = None
    designation: Optional[str] = Field(None, max_length=100)
    reporting_manager_id: Optional[int] = None
    employment_type: Optional[str] = Field(None, max_length=50)
    joining_date: Optional[date] = None
    employment_status: Optional[str] = Field(None, max_length=50)


class EmployeeSelfUpdate(BaseModel):
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    phone: Optional[str] = Field(None, max_length=50)


class EmployeeStatusUpdate(BaseModel):
    employment_status: str = Field(..., min_length=2, max_length=50)


class EmployeeRead(BaseModel):
    id: int
    employee_code: str
    user_id: int
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    full_name: str
    work_email: Optional[str] = None
    phone: Optional[str] = None
    department_id: Optional[int] = None
    designation: Optional[str] = None
    reporting_manager_id: Optional[int] = None
    employment_type: Optional[str] = None
    joining_date: Optional[date] = None
    employment_status: str = "ACTIVE"
    created_at: datetime
    updated_at: datetime
    department: Optional[DepartmentRead] = None

    model_config = ConfigDict(from_attributes=True)


class EmployeePagination(BaseModel):
    items: List[EmployeeRead]
    total: int
    skip: int
    limit: int
