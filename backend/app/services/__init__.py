from app.services.user_service import UserService, user_service
from app.services.role_service import RoleService, role_service
from app.services.department_service import DepartmentService, department_service
from app.services.employee_service import EmployeeService, employee_service
from app.services.auth_service import AuthService, auth_service
from app.services.hr_service import (
    LeaveService,
    leave_service,
    AttendanceService,
    attendance_service,
    HolidayService,
    holiday_service,
    ResignationService,
    resignation_service,
    PolicyService,
    policy_service,
)

__all__ = [
    "UserService",
    "user_service",
    "RoleService",
    "role_service",
    "DepartmentService",
    "department_service",
    "EmployeeService",
    "employee_service",
    "AuthService",
    "auth_service",
    "LeaveService",
    "leave_service",
    "AttendanceService",
    "attendance_service",
    "HolidayService",
    "holiday_service",
    "ResignationService",
    "resignation_service",
    "PolicyService",
    "policy_service",
]
