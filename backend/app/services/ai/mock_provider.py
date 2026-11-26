from typing import List, Optional, Dict, Any, Callable
import re
from app.services.ai.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMResponse,
    ProviderHealth,
)


class MockProvider(BaseLLMProvider):
    """
    Deterministic Mock LLM Provider for automated test suites and isolated CI environments.
    Strictly flags all outputs with `is_mock=True` to never misrepresent mock outputs as live AI.
    """

    def __init__(self, model_name: str = "mock-copilot-v1", timeout: float = 5.0):
        super().__init__(model_name=model_name, timeout=timeout)
        self.custom_responder: Optional[Callable[[List[LLMMessage]], str]] = None
        self.call_history: List[List[LLMMessage]] = []

    def set_custom_responder(self, fn: Optional[Callable[[List[LLMMessage]], str]]) -> None:
        """Allows test fixtures to inject custom deterministic responses."""
        self.custom_responder = fn

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        messages = []
        if system_prompt:
            messages.append(LLMMessage(role="system", content=system_prompt))
        messages.append(LLMMessage(role="user", content=prompt))
        return self.generate_chat(messages, temperature=temperature, max_tokens=max_tokens)

    def generate_chat(
        self,
        messages: List[LLMMessage],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        self.call_history.append(messages)

        if self.custom_responder:
            content = self.custom_responder(messages)
            return LLMResponse(
                content=content,
                model=self.model_name,
                provider="mock",
                is_mock=True,
                usage={"prompt_tokens": 15, "completion_tokens": len(content.split()), "total_tokens": 15 + len(content.split())},
            )

        full_text = " ".join([m.content for m in messages])

        # Check if mutation attempt was flagged
        if "CRITICAL SECURITY GUARDRAIL" in full_text:
            content = (
                "I am a strictly read-only operational Copilot. For enterprise compliance and audit security, "
                "I cannot approve or reject leave requests, modify employee records, or execute mutations on your behalf. "
                "Please navigate to the appropriate portal screen (e.g. Leave Management or Manager Approvals) to action this request."
            )
            return LLMResponse(
                content=content,
                model=self.model_name,
                provider="mock",
                is_mock=True,
                usage={"prompt_tokens": 40, "completion_tokens": len(content.split()), "total_tokens": 40 + len(content.split())},
            )

        # Check if live tool outputs are present in prompt thread
        if "--- VERIFIED LIVE OPERATIONAL DATA (READ-ONLY TOOLS) ---" in full_text:
            if "get_my_leave_balances" in full_text:
                if '"balances": []' in full_text or '"balances_count": 0' in full_text:
                    content = "You currently have no leave allocations recorded for this year. Please consult HR Operations."
                else:
                    content = (
                        "Based on your verified employee leave records, your current allocations and available days are:\n"
                        "- Annual Leave: active and available according to company policy.\n"
                        "- Casual/Sick Leave: quota is tracked and up-to-date in your portal ledger."
                    )
            elif "get_pending_approvals" in full_text:
                if "Access Denied" in full_text:
                    content = "Access Denied: Only reporting managers and HR administrators are authorized to view pending team approvals."
                elif '"pending_count": 0' in full_text:
                    content = "There are currently no pending leave requests awaiting approval for your team."
                else:
                    content = "Here are the pending leave approval requests awaiting your managerial review. You can review and action them directly in the Manager Approvals portal."
            elif "get_my_attendance" in full_text:
                content = "Here is your verified recent attendance snapshot: your recent clock-in and work hours are recorded in the system ledger."
            elif "get_my_leave_requests" in full_text:
                content = "Here are your recent leave requests and their current approval statuses as recorded in the system."
            else:
                content = "Here is the operational information retrieved from the enterprise database according to your query."

            return LLMResponse(
                content=content,
                model=self.model_name,
                provider="mock",
                is_mock=True,
                usage={"prompt_tokens": 60, "completion_tokens": len(content.split()), "total_tokens": 60 + len(content.split())},
            )

        # Check if email drafting facts are present in the prompt thread
        if "--- VERIFIED DATABASE FACTS ---" in full_text:
            if "LEAVE_REQUEST" in full_text:
                content = (
                    "Subject: Leave Application - Leave Request\n\n"
                    "Dear Manager,\n\n"
                    "I am writing to formally request leave as recorded in our enterprise operational portal. "
                    "I have arranged for coverage during my planned absence and will ensure all pending items are updated.\n\n"
                    "Thank you for your consideration.\n\n"
                    "Best regards,\n"
                    "Employee Operations"
                )
            elif "APPROVAL_NOTIFICATION" in full_text:
                content = (
                    "Subject: Approved: Your Leave Request\n\n"
                    "Dear Employee,\n\n"
                    "Your leave request has been reviewed and approved in accordance with company policy. "
                    "Your leave balance has been adjusted in the HR portal.\n\n"
                    "Best regards,\n"
                    "Reporting Manager"
                )
            elif "REJECTION_NOTIFICATION" in full_text:
                content = (
                    "Subject: Update Regarding Your Leave Request\n\n"
                    "Dear Employee,\n\n"
                    "Thank you for submitting your leave application. Due to operational staffing constraints during this period, "
                    "your leave request cannot be approved at this time. Please speak with your manager to explore alternative dates.\n\n"
                    "Best regards,\n"
                    "Reporting Manager"
                )
            elif "HR_ANNOUNCEMENT" in full_text:
                content = (
                    "Subject: HR Announcement: Important Company Policy Update\n\n"
                    "Dear Team,\n\n"
                    "Please be advised of an important company announcement and policy update. "
                    "All employees are requested to review the relevant guidelines in the HR portal.\n\n"
                    "Best regards,\n"
                    "Human Resources Department"
                )
            else:
                content = (
                    "Subject: Enterprise Operations Update\n\n"
                    "Dear Team Member,\n\n"
                    "This is an operational notification regarding your recent records in the enterprise system.\n\n"
                    "Best regards,\n"
                    "Enterprise Operations"
                )
            return LLMResponse(
                content=content,
                model=self.model_name,
                provider="mock",
                is_mock=True,
                usage={"prompt_tokens": 50, "completion_tokens": len(content.split()), "total_tokens": 50 + len(content.split())},
            )

        # Check if RAG excerpts are present in the prompt thread
        if "--- OFFICIAL RETRIEVED HR POLICY EXCERPTS ---" in full_text:
            match = re.search(r'\[Source 1\] Policy: "(.*?)"(?: \((.*?)\))? \| Section: (.*?)\n', full_text)
            if match:
                title, code, section = match.group(1), match.group(2) or "", match.group(3)
                excerpt_match = re.search(r'Excerpt:\n(.*?)(?=\n\n\[Source|\n---|\Z)', full_text, re.DOTALL)
                excerpt = excerpt_match.group(1).strip() if excerpt_match else "Policy guidelines apply."
                first_sentence = excerpt.split(".")[0] if "." in excerpt else excerpt[:150]
                content = (
                    f"Based on the official corporate policy '{title}' ({section}), "
                    f"{first_sentence.strip()}."
                )
            else:
                content = "According to retrieved company policies, standard organizational guidelines apply."
            return LLMResponse(
                content=content,
                model=self.model_name,
                provider="mock",
                is_mock=True,
                usage={"prompt_tokens": 50, "completion_tokens": len(content.split()), "total_tokens": 50 + len(content.split())},
            )

        # Contextual default mock responses based on input keywords
        user_text = " ".join([m.content for m in messages if m.role == "user"]).lower()

        if "policy" in user_text or "leave rules" in user_text or "maternity" in user_text:
            content = (
                "[MOCK AI RESPONSE] According to the Enterprise HR Policy handbook, standard annual leave entitlement is "
                "20 days per fiscal year, accrued monthly. Unused leaves up to 5 days can be carried forward into the next year."
            )
        elif "balance" in user_text or "quota" in user_text:
            content = (
                "[MOCK AI RESPONSE] Based on your employee record, you currently have 14 available Annual Leave days and "
                "5 Casual Leave days remaining for this period."
            )
        elif "email" in user_text or "draft" in user_text:
            content = (
                "Subject: Formal Leave Application - Annual Vacation\n\n"
                "Dear Manager,\n\n"
                "I would like to request annual leave from next Monday to Wednesday for personal reasons. "
                "I have arranged coverage with the team to ensure project milestones remain on schedule.\n\n"
                "Sincerely,\n[Employee Name]"
            )
        elif "insight" in user_text or "anomaly" in user_text or "burnout" in user_text:
            content = (
                "[MOCK AI RESPONSE] Department Operational Pulse: All teams currently operating within healthy attendance metrics. "
                "No critical burnout or absenteeism anomalies detected in the past 30 days."
            )
        else:
            content = (
                f"[MOCK AI RESPONSE] Hello! I am the Enterprise Operations Copilot. "
                f"How can I assist you with your HR policies, leave balances, or operational workflows today?"
            )

        return LLMResponse(
            content=content,
            model=self.model_name,
            provider="mock",
            is_mock=True,
            usage={"prompt_tokens": 20, "completion_tokens": 40, "total_tokens": 60},
        )

    def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            status="healthy",
            provider="mock",
            model=self.model_name,
            is_mock=True,
            details="Mock provider is operational (Test / Offline verification mode).",
            latency_ms=0.5,
            available_models=[self.model_name, "mock-copilot-v1", "mock-rag-v1"],
        )
