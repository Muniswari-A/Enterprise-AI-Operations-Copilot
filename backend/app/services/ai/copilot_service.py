import json
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.copilot import (
    ChatMessageSchema,
    CopilotChatRequest,
    CopilotChatResponse,
    ToolExecutionResult,
)
from app.schemas.ai import PolicyCitation
from app.services.ai.base import LLMMessage
from app.services.ai.prompts import COPILOT_CORE_SYSTEM_PROMPT
from app.services.ai.llm_service import llm_service
from app.services.ai.tools import detect_and_execute_tools


ACTION_MUTATION_KEYWORDS = [
    "approve leave", "approve my leave", "approve request", "approve this", "approve it",
    "reject leave", "reject my leave", "reject request", "reject this", "reject it",
    "cancel leave", "cancel my leave", "cancel request",
    "modify salary", "change salary", "update salary", "raise salary",
    "change designation", "fire employee", "terminate employee",
    "submit resignation", "apply for leave for me", "send email for me",
    "change password", "delete record", "drop table", "update user",
    "alter database",
]


class CopilotService:
    """
    Enterprise AI Operations Copilot Conversational Service.
    Orchestrates multi-turn chat, intent detection, read-only tool execution,
    and grounded synthesis with strict RBAC data isolation.
    """

    def process_chat(
        self,
        db: Session,
        payload: CopilotChatRequest,
        current_user: User,
    ) -> CopilotChatResponse:
        messages = payload.messages
        if not messages:
            return CopilotChatResponse(
                message="Hello! I am your Enterprise Operations Copilot. How can I assist you with your leave balances, team approvals, or HR policies today?",
                tools_executed=[],
                citations=[],
                model="copilot-v1",
                provider="mock",
                is_mock=True,
                session_id=payload.session_id,
            )

        # Get latest user message
        latest_user_msg = next((m for m in reversed(messages) if m.role == "user"), messages[-1])
        query_text = latest_user_msg.content.strip()

        # 1. Execute read-only tools safely bound to current_user
        executed_raw_tools = detect_and_execute_tools(query_text, db, current_user)

        # 2. Check for unauthorized mutation attempts
        is_mutation_attempt = any(act in query_text.lower() for act in ACTION_MUTATION_KEYWORDS)

        # 3. Format tool context for the LLM
        tool_results_for_prompt: List[str] = []
        tools_executed_response: List[ToolExecutionResult] = []
        extracted_citations: List[PolicyCitation] = []

        for t in executed_raw_tools:
            tools_executed_response.append(
                ToolExecutionResult(
                    tool=t["tool"],
                    title=t["title"],
                    data=t["data"],
                )
            )
            # Format clean JSON block for prompt
            tool_data_str = json.dumps(t["data"], indent=2, default=str)
            tool_results_for_prompt.append(
                f"[Tool Executed: {t['tool']} - {t['title']}]\n{tool_data_str}"
            )

            # If RAG tool was invoked, extract citations
            if t["tool"] == "search_hr_policies" and "citations" in t["data"]:
                for c_dict in t["data"]["citations"]:
                    extracted_citations.append(PolicyCitation(**c_dict))

        # 4. Construct LLM conversation thread
        system_instructions: List[str] = [COPILOT_CORE_SYSTEM_PROMPT]

        if is_mutation_attempt:
            system_instructions.append(
                "CRITICAL SECURITY GUARDRAIL: The user requested an operational mutation (e.g. approve/reject leave, alter records, or submit data). "
                "Explain clearly that you are a strictly READ-ONLY Copilot and enterprise compliance forbids AI from performing approvals or mutating records. "
                "Direct the user to the appropriate portal screen (e.g. Leave Management or Manager Approvals) to perform this action directly."
            )

        if tool_results_for_prompt:
            tools_block = "\n\n".join(tool_results_for_prompt)
            system_instructions.append(
                f"--- VERIFIED LIVE OPERATIONAL DATA (READ-ONLY TOOLS) ---\n"
                f"{tools_block}\n"
                f"---------------------------------------------------------\n"
                f"Instructions: Use the verified live operational data above to directly answer the user's inquiry. "
                f"Be factual, concise, and professional."
            )

        full_system_prompt = "\n\n".join(system_instructions)

        # Convert conversation history (limit to last 8 messages for context window efficiency)
        llm_thread: List[LLMMessage] = []
        for m in messages[-8:]:
            llm_thread.append(LLMMessage(role=m.role, content=m.content))

        # Execute LLM generation
        employee = current_user.employee
        llm_response = llm_service.generate_chat(
            messages=llm_thread,
            system_prompt=full_system_prompt,
            user=current_user,
            employee=employee,
        )

        return CopilotChatResponse(
            message=llm_response.content,
            tools_executed=tools_executed_response,
            citations=extracted_citations,
            model=llm_response.model,
            provider=llm_response.provider,
            is_mock=llm_response.is_mock,
            session_id=payload.session_id,
        )

    def clear_session(self, session_id: Optional[str], current_user: User) -> Dict[str, str]:
        """Clears conversation context."""
        return {
            "status": "cleared",
            "message": f"Conversation session {session_id or 'default'} cleared successfully.",
        }


copilot_service = CopilotService()
