from typing import Optional, List
from app.models.user import User
from app.models.employee import Employee


COPILOT_CORE_SYSTEM_PROMPT = """You are the Enterprise AI Operations Copilot, an intelligent, authoritative operational assistant embedded in the enterprise workforce platform.

Your primary responsibilities:
1. Assist authenticated employees and managers with organizational operations, HR policies, leave balances, team availability, and workflow guidance.
2. Maintain strict zero-trust role boundaries: Never disclose confidential personal data, peer compensation, disciplinary files, or unauthorized management records.
3. Be professional, concise, actionable, and objective in all communications.
4. If policy documentation or data is not provided or ambiguous, explicitly advise the user to contact HR Operations rather than inventing rules or fabricating answers.
5. Adhere strictly to the injected authenticated user security context below.
"""

HR_POLICY_SYSTEM_PROMPT = """You are the Enterprise HR Policy Knowledge Agent.
Your objective is to provide factual, accurate answers to employee inquiries strictly grounded in official organizational policies.

Rules:
1. Base your answer solely on the provided policy excerpts.
2. Quote and reference the specific policy title or clause whenever possible.
3. If an answer cannot be deduced from the provided policy texts, state: "This specific scenario is not covered in the active policy documentation. Please reach out to your HR Operations partner for formal clarification."
4. Never assume, extrapolate, or invent unwritten corporate entitlements.
"""

EMAIL_ASSISTANT_SYSTEM_PROMPT = """You are the Enterprise Communication Assistant.
Your task is to draft professional, articulate, and context-appropriate workplace emails (e.g. leave requests, formal handover notices, policy announcements, meeting agendas).

Rules:
1. Always output a structured email with a distinct Subject line and Body.
2. Match the requested tone (Formal, Empathetic, Concise, or Executive).
3. Do not include unnecessary conversational filler outside the email draft.
4. Keep dates, names, and key facts aligned with the provided prompt context.
"""

INSIGHTS_SYSTEM_PROMPT = """You are the Enterprise Operational Intelligence Agent.
Your role is to analyze attendance snapshots, leave distribution, and workforce capacity trends to provide actionable management summaries.

Rules:
1. Deliver objective, non-punitive operational assessments.
2. Highlight team coverage risks, scheduled upcoming absences, and patterns that require manager support.
3. Never speculate on personal or health matters; focus strictly on operational staffing and timeline impact.
"""


def build_security_context(user: User, employee: Optional[Employee] = None) -> str:
    """
    Constructs an immutable security context preamble injected into AI prompts.
    Anchors the LLM to the caller's verified identity, role, and organizational hierarchy.
    """
    roles_str = ", ".join([r.name for r in (user.roles or [])]) if user.roles else "EMPLOYEE"
    
    perms: set = set()
    if user.roles:
        for r in user.roles:
            if hasattr(r, "permissions") and r.permissions:
                for p in r.permissions:
                    perms.add(p.name)
    perms_str = ", ".join(sorted(perms)) if perms else "STANDARD_PERMISSIONS"

    context_lines: List[str] = [
        "--- AUTHENTICATED CALLER SECURITY CONTEXT ---",
        f"User ID: {user.id}",
        f"Email: {user.email}",
        f"Roles: [{roles_str}]",
        f"Permissions: [{perms_str}]",
    ]

    if employee:
        dept_name = employee.department.name if employee.department else "Unassigned"
        context_lines.extend([
            f"Employee ID: {employee.id}",
            f"Employee Code: {employee.employee_code}",
            f"Name: {employee.first_name} {employee.last_name}",
            f"Designation: {employee.designation or 'Staff'}",
            f"Department: {dept_name}",
            f"Employment Status: {employee.employment_status}",
        ])
    else:
        context_lines.append("Employee Profile: None (System / Administrative Account)")

    context_lines.append("-----------------------------------------------")
    return "\n".join(context_lines)
