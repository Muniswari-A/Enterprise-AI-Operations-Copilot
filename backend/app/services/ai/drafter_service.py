import re
from typing import Optional, Dict, Any, Set
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.employee import Employee
from app.models.hr import LeaveRequest, HRPolicy
from app.core.roles_data import ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER
from app.services.ai.llm_service import llm_service
from app.schemas.drafter import (
    EmailDraftGenerateRequest,
    EmailDraftGenerateResponse,
)


def _get_user_roles(user: User) -> Set[str]:
    return {role.name for role in (user.roles or [])}


def _is_admin_or_hr(user: User) -> bool:
    roles = _get_user_roles(user)
    return ROLE_SUPER_ADMIN in roles or ROLE_HR_ADMIN in roles


def _is_manager(user: User) -> bool:
    roles = _get_user_roles(user)
    return ROLE_MANAGER in roles or _is_admin_or_hr(user)


class GenerativeEmailDrafterService:
    """
    AI-assisted email drafting service.
    Grounds drafts in verified database records (employees, leaves, policies).
    Never sends emails automatically: all outputs are strictly editable drafts.
    """

    def generate_draft(
        self,
        db: Session,
        payload: EmailDraftGenerateRequest,
        current_user: User,
    ) -> EmailDraftGenerateResponse:
        draft_type = payload.draft_type.upper().strip()
        is_hr = _is_admin_or_hr(current_user)
        is_mgr = _is_manager(current_user)
        caller_employee = current_user.employee

        # 1. Enforce Role-Based Permissions
        if draft_type == "HR_ANNOUNCEMENT" and not is_hr:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access Denied: Only HR Administrators and Super Admins can generate organizational announcement drafts.",
            )

        if draft_type in ["APPROVAL_NOTIFICATION", "REJECTION_NOTIFICATION"] and not is_mgr:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access Denied: Only reporting managers and HR administrators can generate leave approval or rejection notification drafts.",
            )

        grounded_facts: Dict[str, Any] = {
            "draft_type": draft_type,
            "caller_name": caller_employee.full_name if caller_employee else current_user.email,
            "caller_email": current_user.email,
        }

        recipient_to = payload.recipient_email or ""

        # 2. Grounding in Leave Request Database Record
        leave_req: Optional[LeaveRequest] = None
        if payload.leave_request_id:
            leave_req = db.query(LeaveRequest).filter(LeaveRequest.id == payload.leave_request_id).first()
            if not leave_req:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Leave request #{payload.leave_request_id} not found in the database.",
                )

            # Security check: Caller must be the request owner, the employee's manager, or HR/Admin
            req_emp = leave_req.employee
            is_owner = caller_employee and caller_employee.id == leave_req.employee_id
            is_direct_mgr = (
                caller_employee
                and req_emp
                and req_emp.reporting_manager_id == caller_employee.id
            )

            if not (is_owner or is_direct_mgr or is_hr):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access Denied: You do not have permission to draft emails for this leave request.",
                )

            grounded_facts.update({
                "leave_request_id": leave_req.id,
                "employee_name": req_emp.full_name if req_emp else f"Employee #{leave_req.employee_id}",
                "employee_code": req_emp.employee_code if req_emp else "",
                "leave_type": leave_req.leave_type.name if leave_req.leave_type else "Leave",
                "start_date": str(leave_req.start_date),
                "end_date": str(leave_req.end_date),
                "days_count": leave_req.days_count,
                "reason": leave_req.reason or "Personal",
                "status": leave_req.status,
            })

            # Auto-populate recipient if not specified
            if not recipient_to:
                if draft_type == "LEAVE_REQUEST" and req_emp and req_emp.reporting_manager:
                    recipient_to = req_emp.reporting_manager.work_email or (
                        req_emp.reporting_manager.user.email if req_emp.reporting_manager.user else ""
                    )
                    grounded_facts["manager_name"] = req_emp.reporting_manager.full_name
                elif draft_type in ["APPROVAL_NOTIFICATION", "REJECTION_NOTIFICATION"] and req_emp:
                    recipient_to = req_emp.work_email or (req_emp.user.email if req_emp.user else "")

        # 3. Grounding in HR Policy Database Record
        if payload.policy_code:
            policy = (
                db.query(HRPolicy)
                .filter(HRPolicy.code == payload.policy_code, HRPolicy.is_active == True)
                .first()
            )
            if not policy:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Active HR policy with code '{payload.policy_code}' not found.",
                )
            grounded_facts.update({
                "policy_code": policy.code,
                "policy_title": policy.title,
                "policy_category": policy.category,
                "policy_excerpt": policy.content[:300].strip(),
            })

        if payload.announcement_topic:
            grounded_facts["announcement_topic"] = payload.announcement_topic

        if payload.additional_context:
            grounded_facts["additional_context"] = payload.additional_context

        # 4. Construct AI System Prompt & User Prompt
        system_prompt = (
            "You are the Enterprise AI Communication Assistant.\n"
            "Your objective is to generate an accurate, polished, and professional corporate email draft based STRICTLY on verified database facts.\n"
            "Rules:\n"
            "1. Ground all details (names, dates, days, reasons, policies) in the verified factual data below.\n"
            "2. Never invent unverified dates, policy numbers, or company benefits.\n"
            "3. Format the output with clear 'Subject: <subject>' on line 1, followed by a blank line, then the email body.\n"
            "4. Do NOT include markdown code fences (```). Output plain text."
        )

        facts_bullet_points = "\n".join(f"- {k}: {v}" for k, v in grounded_facts.items())
        user_prompt = (
            f"Please draft a professional corporate email of type '{draft_type}'.\n\n"
            f"--- VERIFIED DATABASE FACTS ---\n"
            f"{facts_bullet_points}\n"
            f"-------------------------------\n\n"
            f"User Guidance / Context: {payload.additional_context or 'None provided'}\n\n"
            f"Generate the subject line and complete email draft."
        )

        # 5. Execute LLM Generation
        llm_response = llm_service.generate(
            prompt=user_prompt,
            system_prompt=system_prompt,
            user=current_user,
            employee=caller_employee,
            temperature=0.2,
            max_tokens=250,
        )

        raw_content = llm_response.content.strip()

        # 6. Parse Subject and Body
        subject = ""
        body = raw_content

        subject_match = re.search(r"^(?:Subject:\s*)(.+)$", raw_content, re.MULTILINE | re.IGNORECASE)
        if subject_match:
            subject = subject_match.group(1).strip()
            # Remove the Subject line from the body
            body = re.sub(r"^(?:Subject:\s*).+$\n*", "", raw_content, flags=re.MULTILINE | re.IGNORECASE).strip()
        else:
            # Fallback subject synthesis based on draft type and verified data
            if draft_type == "LEAVE_REQUEST":
                emp_name = grounded_facts.get("employee_name", "Employee")
                ltype = grounded_facts.get("leave_type", "Leave")
                subject = f"Leave Application - {emp_name} ({ltype})"
            elif draft_type == "APPROVAL_NOTIFICATION":
                ltype = grounded_facts.get("leave_type", "Leave")
                subject = f"Approved: Leave Application for {ltype}"
            elif draft_type == "REJECTION_NOTIFICATION":
                ltype = grounded_facts.get("leave_type", "Leave")
                subject = f"Update: Leave Application for {ltype}"
            elif draft_type == "HR_ANNOUNCEMENT":
                topic = grounded_facts.get("announcement_topic") or grounded_facts.get("policy_title") or "Notice"
                subject = f"HR Announcement: {topic}"
            else:
                subject = "Enterprise Operations Notification"

        return EmailDraftGenerateResponse(
            draft_type=draft_type,
            subject=subject,
            body=body,
            recipient_to=recipient_to,
            is_ai_draft=True,
            auto_sent=False,
            grounded_facts=grounded_facts,
            model=llm_response.model,
            provider=llm_response.provider,
            is_mock=llm_response.is_mock,
        )


drafter_service = GenerativeEmailDrafterService()
