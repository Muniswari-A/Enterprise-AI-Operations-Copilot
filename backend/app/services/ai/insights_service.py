from datetime import datetime, timezone
from typing import List, Optional, Set
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.user import User
from app.models.employee import Employee
from app.models.department import Department
from app.models.hr import AttendanceRecord, LeaveBalance, LeaveRequest, LeaveType
from app.core.roles_data import ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER
from app.schemas.insights import (
    AttendanceInsightSummary,
    LeaveTypeBreakdown,
    LeaveUtilizationSummary,
    PendingApprovalSummary,
    DepartmentOperationalSummary,
    OperationalInsightsResponse,
)


def _get_user_roles(user: User) -> Set[str]:
    return {role.name for role in (user.roles or [])}


def _is_admin_or_hr(user: User) -> bool:
    roles = _get_user_roles(user)
    return ROLE_SUPER_ADMIN in roles or ROLE_HR_ADMIN in roles


def _is_manager(user: User) -> bool:
    roles = _get_user_roles(user)
    return ROLE_MANAGER in roles or _is_admin_or_hr(user)


class OperationalInsightsService:
    """
    Computes deterministic, role-isolated operational metrics directly from SQLite records.
    Never invents statistics or productivity metrics.
    """

    def get_insights(self, db: Session, current_user: User) -> OperationalInsightsResponse:
        roles = _get_user_roles(current_user)
        is_hr_admin = _is_admin_or_hr(current_user)
        is_mgr = _is_manager(current_user)

        # 1. Determine Scope and Target Employee IDs
        if is_hr_admin:
            scope = "ORGANIZATION"
            role_desc = "Organization-wide operational overview (HR Admin / Executive view)"
            target_emps = db.query(Employee).all()
            target_emp_ids = [e.id for e in target_emps]
            subordinate_ids = target_emp_ids
        elif is_mgr:
            scope = "MANAGER"
            role_desc = "Reporting team operational overview (Manager view)"
            if current_user.employee:
                mgr_emp_id = current_user.employee.id
                subordinates = db.query(Employee).filter(Employee.reporting_manager_id == mgr_emp_id).all()
                subordinate_ids = [s.id for s in subordinates]
                # Include manager themselves in metrics
                target_emp_ids = list(set(subordinate_ids + [mgr_emp_id]))
            else:
                target_emp_ids = []
                subordinate_ids = []
        else:
            scope = "EMPLOYEE"
            role_desc = "Personal operational summary (Employee view)"
            if current_user.employee:
                target_emp_ids = [current_user.employee.id]
            else:
                target_emp_ids = []
            subordinate_ids = []

        data_limitations: List[str] = []

        # 2. Attendance Summary
        if not target_emp_ids:
            attendance_summary = AttendanceInsightSummary()
            date_range = "No Data"
            data_limitations.append("No active employee profile linked to user account.")
        else:
            att_records = (
                db.query(AttendanceRecord)
                .filter(AttendanceRecord.employee_id.in_(target_emp_ids))
                .all()
            )

            if not att_records:
                attendance_summary = AttendanceInsightSummary()
                date_range = "No Records Logged"
                data_limitations.append("No attendance records logged for the current scope.")
            else:
                total_att = len(att_records)
                present_cnt = sum(1 for a in att_records if a.status == "PRESENT")
                half_day_cnt = sum(1 for a in att_records if a.status == "HALF_DAY")
                absent_cnt = sum(1 for a in att_records if a.status == "ABSENT")
                late_cnt = sum(1 for a in att_records if a.is_late)
                early_cnt = sum(1 for a in att_records if a.is_early_departure)
                total_hrs = sum(a.work_hours or 0.0 for a in att_records)
                avg_hrs = round(total_hrs / total_att, 2) if total_att > 0 else 0.0

                min_date = min(a.date for a in att_records)
                max_date = max(a.date for a in att_records)
                date_range = f"{min_date} to {max_date}" if min_date != max_date else str(min_date)

                attendance_summary = AttendanceInsightSummary(
                    total_records=total_att,
                    present_count=present_cnt,
                    half_day_count=half_day_cnt,
                    absent_count=absent_cnt,
                    late_arrivals_count=late_cnt,
                    early_departures_count=early_cnt,
                    total_work_hours=round(total_hrs, 2),
                    average_work_hours=avg_hrs,
                )

        # 3. Leave Utilization Summary
        if not target_emp_ids:
            leave_summary = LeaveUtilizationSummary()
        else:
            balances = (
                db.query(LeaveBalance)
                .filter(LeaveBalance.employee_id.in_(target_emp_ids))
                .all()
            )

            if not balances:
                leave_summary = LeaveUtilizationSummary()
                data_limitations.append("No leave allocations currently established in the database for this scope.")
            else:
                type_map = {}
                for b in balances:
                    type_name = b.leave_type.name if b.leave_type else "General Leave"
                    if type_name not in type_map:
                        type_map[type_name] = {
                            "allocated": 0.0,
                            "used": 0.0,
                            "pending": 0.0,
                            "available": 0.0,
                        }
                    type_map[type_name]["allocated"] += b.allocated_days + b.carried_forward_days
                    type_map[type_name]["used"] += b.used_days
                    type_map[type_name]["pending"] += b.pending_days
                    type_map[type_name]["available"] += b.available_days

                type_breakdowns = [
                    LeaveTypeBreakdown(
                        leave_type=t_name,
                        allocated_days=vals["allocated"],
                        used_days=vals["used"],
                        pending_days=vals["pending"],
                        available_days=vals["available"],
                    )
                    for t_name, vals in type_map.items()
                ]

                tot_alloc = sum(t.allocated_days for t in type_breakdowns)
                tot_used = sum(t.used_days for t in type_breakdowns)
                tot_pend = sum(t.pending_days for t in type_breakdowns)
                tot_avail = sum(t.available_days for t in type_breakdowns)
                util_rate = round((tot_used / tot_alloc * 100), 1) if tot_alloc > 0 else 0.0

                leave_summary = LeaveUtilizationSummary(
                    total_allocated_days=tot_alloc,
                    total_used_days=tot_used,
                    total_pending_days=tot_pend,
                    total_available_days=tot_avail,
                    utilization_rate_percentage=util_rate,
                    by_type=type_breakdowns,
                )

        # 4. Pending Leave Approvals
        pending_list: List[PendingApprovalSummary] = []
        if is_hr_admin or is_mgr:
            if subordinate_ids:
                pending_reqs = (
                    db.query(LeaveRequest)
                    .filter(
                        LeaveRequest.status == "PENDING",
                        LeaveRequest.employee_id.in_(subordinate_ids),
                    )
                    .order_by(LeaveRequest.created_at.asc())
                    .all()
                )
                for r in pending_reqs:
                    emp_name = (
                        f"{r.employee.first_name} {r.employee.last_name}"
                        if r.employee
                        else f"Employee #{r.employee_id}"
                    )
                    emp_code = r.employee.employee_code if r.employee else f"ID: {r.employee_id}"
                    pending_list.append(
                        PendingApprovalSummary(
                            request_id=r.id,
                            employee_id=r.employee_id,
                            employee_name=emp_name,
                            employee_code=emp_code,
                            leave_type=r.leave_type.name if r.leave_type else "Leave",
                            start_date=str(r.start_date),
                            end_date=str(r.end_date),
                            days_count=r.days_count,
                            applied_at=str(r.created_at),
                            reason=r.reason,
                        )
                    )

        # 5. Department Summaries (Strictly Organization / HR Admin Scope)
        dept_summaries: Optional[List[DepartmentOperationalSummary]] = None
        if is_hr_admin:
            dept_summaries = []
            departments = db.query(Department).all()
            for d in departments:
                dept_emps = [e.id for e in d.employees] if d.employees else []
                headcount = len(dept_emps)
                if headcount > 0:
                    used_days = (
                        db.query(func.coalesce(func.sum(LeaveBalance.used_days), 0.0))
                        .filter(LeaveBalance.employee_id.in_(dept_emps))
                        .scalar()
                    )
                    att_count = (
                        db.query(func.count(AttendanceRecord.id))
                        .filter(AttendanceRecord.employee_id.in_(dept_emps))
                        .scalar()
                    )
                else:
                    used_days = 0.0
                    att_count = 0

                dept_summaries.append(
                    DepartmentOperationalSummary(
                        department_id=d.id,
                        department_name=d.name,
                        department_code=d.code,
                        headcount=headcount,
                        total_leave_days_used=float(used_days),
                        attendance_records_count=int(att_count),
                    )
                )

        if not data_limitations:
            data_limitations.append("Factual metrics calculated strictly from verified database records.")

        return OperationalInsightsResponse(
            scope=scope,
            role_description=role_desc,
            calculated_at=datetime.now(timezone.utc).isoformat(),
            date_range=date_range,
            data_limitations=data_limitations,
            attendance=attendance_summary,
            leave_utilization=leave_summary,
            pending_approvals=pending_list,
            pending_approvals_count=len(pending_list),
            department_summaries=dept_summaries,
        )


insights_service = OperationalInsightsService()
