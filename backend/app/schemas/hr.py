from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field


# ==========================================
# 1. LEAVE TYPE SCHEMAS
# ==========================================

class LeaveTypeBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    code: str = Field(..., min_length=2, max_length=50)
    description: Optional[str] = Field(None, max_length=255)
    default_days_per_year: float = Field(12.0, ge=0.0)
    is_carry_forward_allowed: bool = False
    max_carry_forward_days: float = Field(0.0, ge=0.0)
    is_active: bool = True


class LeaveTypeCreate(LeaveTypeBase):
    pass


class LeaveTypeUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    code: Optional[str] = Field(None, min_length=2, max_length=50)
    description: Optional[str] = Field(None, max_length=255)
    default_days_per_year: Optional[float] = Field(None, ge=0.0)
    is_carry_forward_allowed: Optional[bool] = None
    max_carry_forward_days: Optional[float] = Field(None, ge=0.0)
    is_active: Optional[bool] = None


class LeaveTypeRead(LeaveTypeBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# 2. LEAVE BALANCE & TRANSACTION SCHEMAS
# ==========================================

class LeaveBalanceBase(BaseModel):
    employee_id: int
    leave_type_id: int
    year: int
    allocated_days: float = 0.0
    carried_forward_days: float = 0.0
    used_days: float = 0.0
    pending_days: float = 0.0


class LeaveBalanceCreate(BaseModel):
    employee_id: int
    leave_type_id: int
    year: int
    allocated_days: float = Field(12.0, ge=0.0)
    carried_forward_days: float = Field(0.0, ge=0.0)


class LeaveBalanceAdjustment(BaseModel):
    days: float = Field(..., description="Positive to credit days, negative to deduct days")
    remarks: Optional[str] = Field(None, max_length=255)


class LeaveBalanceRead(LeaveBalanceBase):
    id: int
    available_days: float = 0.0
    leave_type: Optional[LeaveTypeRead] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LeaveTransactionRead(BaseModel):
    id: int
    balance_id: int
    employee_id: int
    transaction_type: str
    days: float
    previous_balance: float
    new_balance: float
    reference_id: Optional[int] = None
    remarks: Optional[str] = None
    acted_by_user_id: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# 3. LEAVE REQUEST SCHEMAS
# ==========================================

class LeaveRequestCreate(BaseModel):
    leave_type_id: int
    start_date: date
    end_date: date
    reason: Optional[str] = Field(None, max_length=500)


class LeaveRequestAction(BaseModel):
    status: str = Field(..., description="APPROVED, REJECTED, or CANCELLED")
    rejection_reason: Optional[str] = Field(None, max_length=500)


class LeaveRequestRead(BaseModel):
    id: int
    employee_id: int
    leave_type_id: int
    start_date: date
    end_date: date
    days_count: float
    reason: Optional[str] = None
    status: str
    action_by_user_id: Optional[int] = None
    action_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    leave_type: Optional[LeaveTypeRead] = None

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# 4. ATTENDANCE SCHEMAS
# ==========================================

class AttendanceCheckInRequest(BaseModel):
    notes: Optional[str] = Field(None, max_length=255)


class AttendanceCheckOutRequest(BaseModel):
    notes: Optional[str] = Field(None, max_length=255)


class AttendanceRecordRead(BaseModel):
    id: int
    employee_id: int
    date: date
    check_in: Optional[datetime] = None
    check_out: Optional[datetime] = None
    work_hours: Optional[float] = None
    status: str
    is_late: bool = False
    is_early_departure: bool = False
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# 5. COMPANY HOLIDAY SCHEMAS
# ==========================================

class CompanyHolidayBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    date: date
    year: int
    description: Optional[str] = Field(None, max_length=255)
    department_id: Optional[int] = None
    is_active: bool = True


class CompanyHolidayCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    date: date
    description: Optional[str] = Field(None, max_length=255)
    department_id: Optional[int] = None
    is_active: bool = True


class CompanyHolidayUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    date: Optional[date] = None
    description: Optional[str] = Field(None, max_length=255)
    department_id: Optional[int] = None
    is_active: Optional[bool] = None


class CompanyHolidayRead(CompanyHolidayBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# 6. RESIGNATION SCHEMAS
# ==========================================

class ResignationSubmitRequest(BaseModel):
    proposed_last_working_day: date
    reason: Optional[str] = Field(None, max_length=1000)


class ResignationReviewRequest(BaseModel):
    status: str = Field(..., description="UNDER_REVIEW, APPROVED, REJECTED, WITHDRAWN, or COMPLETED")
    manager_feedback: Optional[str] = Field(None, max_length=1000)
    hr_feedback: Optional[str] = Field(None, max_length=1000)
    confirmed_last_working_day: Optional[date] = None
    exit_interview_completed: Optional[bool] = None
    company_assets_returned: Optional[bool] = None


class ResignationRequestRead(BaseModel):
    id: int
    employee_id: int
    resignation_date: date
    proposed_last_working_day: date
    confirmed_last_working_day: Optional[date] = None
    reason: Optional[str] = None
    status: str
    manager_feedback: Optional[str] = None
    hr_feedback: Optional[str] = None
    exit_interview_completed: bool = False
    company_assets_returned: bool = False
    action_by_user_id: Optional[int] = None
    action_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# 7. HR POLICY SCHEMAS
# ==========================================

class HRPolicyBase(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    code: str = Field(..., min_length=2, max_length=50)
    category: str = Field(..., min_length=2, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    content: str = Field(..., min_length=10)
    effective_date: date
    version: str = Field("1.0", max_length=50)
    is_active: bool = True


class HRPolicyCreate(HRPolicyBase):
    pass


class HRPolicyUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=200)
    category: Optional[str] = Field(None, min_length=2, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    content: Optional[str] = Field(None, min_length=10)
    effective_date: Optional[date] = None
    version: Optional[str] = Field(None, max_length=50)
    is_active: Optional[bool] = None


class HRPolicyRead(HRPolicyBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
