from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.employee import Employee
from app.models.hr import LeaveBalance, LeaveRequest, AttendanceRecord
from app.core.roles_data import ROLE_MANAGER, ROLE_HR_ADMIN, ROLE_SUPER_ADMIN
from app.services.ai.rag_service import rag_service


def _get_user_roles(user: User) -> set[str]:
    return {role.name for role in (user.roles or [])}


def _is_admin_or_hr(user: User) -> bool:
    roles = _get_user_roles(user)
    return ROLE_SUPER_ADMIN in roles or ROLE_HR_ADMIN in roles


def _is_manager(user: User) -> bool:
    roles = _get_user_roles(user)
    return ROLE_MANAGER in roles or _is_admin_or_hr(user)


# ============================================================================
# READ-ONLY COPILOT TOOLS IMPLEMENTATION
# ============================================================================

def tool_get_my_leave_balances(db: Session, current_user: User) -> Dict[str, Any]:
    """Retrieve verified leave quota and balances for the authenticated caller."""
    if not current_user.employee:
        return {
            "error": "No employee profile associated with the current user account.",
            "balances": [],
        }

    emp_id = current_user.employee.id
    balances = (
        db.query(LeaveBalance)
        .filter(LeaveBalance.employee_id == emp_id)
        .all()
    )

    items = []
    for b in balances:
        items.append({
            "leave_type": b.leave_type.name if b.leave_type else "Leave",
            "allocated_days": b.allocated_days,
            "used_days": b.used_days,
            "pending_days": b.pending_days,
            "available_days": b.available_days,
            "carried_forward_days": b.carried_forward_days,
            "year": b.year,
        })

    return {
        "employee_code": current_user.employee.employee_code,
        "employee_name": f"{current_user.employee.first_name} {current_user.employee.last_name}",
        "balances_count": len(items),
        "balances": items,
    }


def tool_get_my_leave_requests(db: Session, current_user: User) -> Dict[str, Any]:
    """Retrieve recent leave applications and their review statuses for the authenticated caller."""
    if not current_user.employee:
        return {
            "error": "No employee profile associated with the current user account.",
            "requests": [],
        }

    emp_id = current_user.employee.id
    requests = (
        db.query(LeaveRequest)
        .filter(LeaveRequest.employee_id == emp_id)
        .order_by(LeaveRequest.created_at.desc())
        .limit(5)
        .all()
    )

    items = []
    for r in requests:
        items.append({
            "id": r.id,
            "leave_type": r.leave_type.name if r.leave_type else "Leave",
            "start_date": str(r.start_date),
            "end_date": str(r.end_date),
            "days_count": r.days_count,
            "status": r.status,
            "reason": r.reason,
            "rejection_reason": r.rejection_reason,
            "created_at": str(r.created_at),
        })

    return {
        "employee_code": current_user.employee.employee_code,
        "total_recent_requests": len(items),
        "requests": items,
    }


def tool_get_pending_approvals(db: Session, current_user: User) -> Dict[str, Any]:
    """
    Retrieve pending team leave requests awaiting managerial review.
    STRICT SECURITY: Only authorized Managers and HR Administrators can access team pending approvals.
    """
    if not _is_manager(current_user):
        return {
            "error": "Access Denied: Only reporting managers and HR administrators can view pending team approvals.",
            "pending_count": 0,
            "requests": [],
        }

    # If HR Admin or Super Admin, query all pending
    if _is_admin_or_hr(current_user):
        pending = (
            db.query(LeaveRequest)
            .filter(LeaveRequest.status == "PENDING")
            .order_by(LeaveRequest.created_at.asc())
            .limit(10)
            .all()
        )
    else:
        # Manager: only query direct/indirect subordinates
        if not current_user.employee:
            return {"error": "Manager employee record not found.", "pending_count": 0, "requests": []}
        
        # Subordinates query
        mgr_emp_id = current_user.employee.id
        subordinate_emps = db.query(Employee.id).filter(Employee.reporting_manager_id == mgr_emp_id).all()
        sub_ids = [s[0] for s in subordinate_emps]

        if not sub_ids:
            return {"message": "You have no reporting subordinates assigned.", "pending_count": 0, "requests": []}

        pending = (
            db.query(LeaveRequest)
            .filter(LeaveRequest.employee_id.in_(sub_ids), LeaveRequest.status == "PENDING")
            .order_by(LeaveRequest.created_at.asc())
            .limit(10)
            .all()
        )

    items = []
    for r in pending:
        emp_name = f"{r.employee.first_name} {r.employee.last_name}" if r.employee else f"Employee #{r.employee_id}"
        emp_code = r.employee.employee_code if r.employee else f"ID: {r.employee_id}"
        items.append({
            "request_id": r.id,
            "employee_name": emp_name,
            "employee_code": emp_code,
            "leave_type": r.leave_type.name if r.leave_type else "Leave",
            "start_date": str(r.start_date),
            "end_date": str(r.end_date),
            "days_count": r.days_count,
            "reason": r.reason,
            "applied_at": str(r.created_at),
        })

    return {
        "pending_count": len(items),
        "requests": items,
    }


def tool_get_my_attendance(db: Session, current_user: User) -> Dict[str, Any]:
    """Retrieve recent attendance logs and clock-in history for the authenticated caller."""
    if not current_user.employee:
        return {
            "error": "No employee profile associated with the current user account.",
            "records": [],
        }

    emp_id = current_user.employee.id
    records = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.employee_id == emp_id)
        .order_by(AttendanceRecord.date.desc())
        .limit(7)
        .all()
    )

    items = []
    for a in records:
        items.append({
            "date": str(a.date),
            "check_in": a.check_in.strftime("%H:%M:%S") if a.check_in else None,
            "check_out": a.check_out.strftime("%H:%M:%S") if a.check_out else None,
            "work_hours": a.work_hours,
            "status": a.status,
            "is_late": a.is_late,
            "is_early_departure": a.is_early_departure,
        })

    return {
        "employee_code": current_user.employee.employee_code,
        "recent_days_count": len(items),
        "records": items,
    }


def tool_search_hr_policies(db: Session, current_user: User, query: str) -> Dict[str, Any]:
    """Search company HR policies using the semantic RAG service."""
    res = rag_service.query_policies(
        db=db,
        question=query,
        top_k=2,
        current_user=current_user,
    )
    return {
        "found": res.found,
        "answer": res.answer,
        "citations": [c.model_dump() for c in res.citations],
        "retrieval_method": res.retrieval_method,
    }


# ============================================================================
# TOOL INTENT DETECTION & DISPATCHER
# ============================================================================

def detect_and_execute_tools(query: str, db: Session, current_user: User) -> List[Dict[str, Any]]:
    """
    Analyzes user prompt for read-only operational intents and safely executes relevant tools.
    All data queries strictly bound to the authenticated user's session.
    """
    q_lower = query.lower()
    executed_tools: List[Dict[str, Any]] = []

    # 1. Leave Balances Intent
    balance_keywords = ["leave balance", "how many leave", "annual leave days", "casual leave", "vacation balance", "my quota", "remaining leave", "days off left"]
    if any(k in q_lower for k in balance_keywords):
        bal_data = tool_get_my_leave_balances(db, current_user)
        executed_tools.append({
            "tool": "get_my_leave_balances",
            "title": "Employee Leave Balances",
            "data": bal_data,
        })

    # 2. Leave Request Status Intent
    request_keywords = [
        "leave request", "leave requests", "recent leave requests", "my leave requests",
        "leave application", "is my leave approved", "pending leave", "status of my leave",
        "my recent requests", "show my leave", "show my requests"
    ]
    if any(k in q_lower for k in request_keywords):
        req_data = tool_get_my_leave_requests(db, current_user)
        executed_tools.append({
            "tool": "get_my_leave_requests",
            "title": "Recent Leave Requests",
            "data": req_data,
        })

    # 3. Manager/HR Pending Team Approvals Intent
    approval_keywords = ["pending approval", "team leave requests", "approvals for my team", "subordinate leave", "requests to approve", "pending leave approval"]
    if any(k in q_lower for k in approval_keywords):
        appr_data = tool_get_pending_approvals(db, current_user)
        executed_tools.append({
            "tool": "get_pending_approvals",
            "title": "Pending Team Leave Approvals",
            "data": appr_data,
        })

    # 4. Attendance History Intent
    attendance_keywords = [
        "my attendance", "attendance records", "recent attendance", "clock in record",
        "check in time", "hours worked", "was i late", "punch record", "attendance history"
    ]
    if any(k in q_lower for k in attendance_keywords):
        att_data = tool_get_my_attendance(db, current_user)
        executed_tools.append({
            "tool": "get_my_attendance",
            "title": "Recent Attendance Snapshot",
            "data": att_data,
        })

    # 5. HR Policy Inquiries Intent (RAG)
    policy_keywords = ["policy", "guidelines", "rules", "carryover", "maternity", "paternity", "remote work", "probation", "notice period", "resignation notice", "holiday calendar", "work hours policy"]
    if any(k in q_lower for k in policy_keywords) and not any(k in q_lower for k in ["my balance", "my attendance", "clock in"]):
        rag_data = tool_search_hr_policies(db, current_user, query)
        executed_tools.append({
            "tool": "search_hr_policies",
            "title": "HR Corporate Policy Search",
            "data": rag_data,
        })

    return executed_tools
