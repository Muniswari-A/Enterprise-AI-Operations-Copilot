from typing import List, Optional
from pydantic import BaseModel, Field


class AttendanceInsightSummary(BaseModel):
    total_records: int = Field(0, description="Total attendance logs recorded in the period")
    present_count: int = Field(0, description="Count of full-day PRESENT logs")
    half_day_count: int = Field(0, description="Count of HALF_DAY logs")
    absent_count: int = Field(0, description="Count of ABSENT logs")
    late_arrivals_count: int = Field(0, description="Count of late check-ins")
    early_departures_count: int = Field(0, description="Count of early check-outs")
    total_work_hours: float = Field(0.0, description="Cumulative work hours logged")
    average_work_hours: float = Field(0.0, description="Average work hours per active record")


class LeaveTypeBreakdown(BaseModel):
    leave_type: str = Field(..., description="Leave type title")
    allocated_days: float = Field(0.0, description="Total days allocated")
    used_days: float = Field(0.0, description="Total days taken")
    pending_days: float = Field(0.0, description="Days in pending review")
    available_days: float = Field(0.0, description="Remaining available quota")


class LeaveUtilizationSummary(BaseModel):
    total_allocated_days: float = Field(0.0, description="Sum of allocated leave days")
    total_used_days: float = Field(0.0, description="Sum of used leave days")
    total_pending_days: float = Field(0.0, description="Sum of pending leave days")
    total_available_days: float = Field(0.0, description="Sum of available balance")
    utilization_rate_percentage: float = Field(0.0, description="Used days divided by allocated days * 100")
    by_type: List[LeaveTypeBreakdown] = Field(default_factory=list, description="Breakdown per leave type")


class PendingApprovalSummary(BaseModel):
    request_id: int
    employee_id: int
    employee_name: str
    employee_code: str
    leave_type: str
    start_date: str
    end_date: str
    days_count: float
    applied_at: str
    reason: Optional[str] = None


class DepartmentOperationalSummary(BaseModel):
    department_id: int
    department_name: str
    department_code: str
    headcount: int = Field(0, description="Active headcount in department")
    total_leave_days_used: float = Field(0.0, description="Cumulative leave days used by department staff")
    attendance_records_count: int = Field(0, description="Attendance logs recorded for department staff")


class OperationalInsightsResponse(BaseModel):
    scope: str = Field(..., description="Access scope: EMPLOYEE, MANAGER, or ORGANIZATION")
    role_description: str = Field(..., description="Description of the role-based visibility applied")
    calculated_at: str = Field(..., description="Timestamp when metrics were computed from DB")
    date_range: str = Field(..., description="Factual date window of the analyzed records")
    data_limitations: List[str] = Field(default_factory=list, description="Factual caveats regarding sample size and missing periods")
    attendance: AttendanceInsightSummary
    leave_utilization: LeaveUtilizationSummary
    pending_approvals: List[PendingApprovalSummary] = Field(default_factory=list)
    pending_approvals_count: int = Field(0)
    department_summaries: Optional[List[DepartmentOperationalSummary]] = None
