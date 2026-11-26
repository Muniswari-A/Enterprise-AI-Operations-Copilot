from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.api.deps import get_current_active_user
from app.models.user import User
from app.models.employee import Employee
from app.schemas.ai import (
    AIHealthResponse,
    AIGenerateRequest,
    AIChatRequest,
    AIResponseSchema,
    PolicyQueryRequest,
    PolicyQueryResponse,
)
from app.schemas.copilot import (
    CopilotChatRequest,
    CopilotChatResponse,
    CopilotClearRequest,
    CopilotClearResponse,
)
from app.schemas.insights import OperationalInsightsResponse
from app.schemas.drafter import (
    EmailDraftGenerateRequest,
    EmailDraftGenerateResponse,
)
from app.services.ai.base import LLMMessage
from app.services.ai.llm_service import llm_service
from app.services.ai.rag_service import rag_service
from app.services.ai.copilot_service import copilot_service
from app.services.ai.insights_service import insights_service
from app.services.ai.drafter_service import drafter_service

router = APIRouter(prefix="/ai", tags=["AI Operations Foundation"])


@router.get(
    "/health",
    response_model=AIHealthResponse,
    summary="Check AI LLM Provider Health",
    description="Returns diagnostic connectivity and model status for the configured AI provider.",
)
def check_ai_health(
    current_user: User = Depends(get_current_active_user),
):
    health = llm_service.health_check()
    return AIHealthResponse(
        status=health.status,
        provider=health.provider,
        model=health.model,
        is_mock=health.is_mock,
        details=health.details,
        latency_ms=health.latency_ms,
        available_models=health.available_models,
    )


@router.post(
    "/generate",
    response_model=AIResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Generate text completion with security context",
    description="Generates an AI completion. Caller identity and organizational role context are automatically injected.",
)
def generate_ai_text(
    payload: AIGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    employee = current_user.employee
    res = llm_service.generate(
        prompt=payload.prompt,
        system_prompt=payload.system_prompt,
        user=current_user,
        employee=employee,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
    )
    return AIResponseSchema(
        content=res.content,
        model=res.model,
        provider=res.provider,
        is_mock=res.is_mock,
        usage=res.usage,
    )


@router.post(
    "/chat",
    response_model=AIResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Chat conversation completion with security context",
    description="Processes a multi-turn chat conversation thread with verified caller identity injection.",
)
def chat_ai_conversation(
    payload: AIChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    employee = current_user.employee
    domain_messages = [LLMMessage(role=m.role, content=m.content) for m in payload.messages]
    res = llm_service.generate_chat(
        messages=domain_messages,
        system_prompt=payload.system_prompt,
        user=current_user,
        employee=employee,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
    )
    return AIResponseSchema(
        content=res.content,
        model=res.model,
        provider=res.provider,
        is_mock=res.is_mock,
        usage=res.usage,
    )


@router.post(
    "/policy-query",
    response_model=PolicyQueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Query Corporate HR Policies with RAG",
    description="Retrieves semantically matching policy sections from the database and synthesizes a grounded answer with verified citations.",
)
def query_hr_policies_rag(
    payload: PolicyQueryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return rag_service.query_policies(
        db=db,
        question=payload.question,
        category=payload.category,
        top_k=payload.top_k,
        current_user=current_user,
    )


# ============================================================================
# COPILOT INTERACTIVE CHAT & TOOL EXECUTION ENDPOINTS
# ============================================================================

@router.post(
    "/copilot/chat",
    response_model=CopilotChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Interactive Copilot Chat with Read-Only Tools",
    description="Processes multi-turn conversation with contextual intent detection and safe read-only tool calling.",
)
def copilot_chat(
    payload: CopilotChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return copilot_service.process_chat(
        db=db,
        payload=payload,
        current_user=current_user,
    )


@router.post(
    "/copilot/clear",
    response_model=CopilotClearResponse,
    status_code=status.HTTP_200_OK,
    summary="Clear Copilot Conversation Session",
    description="Resets active conversation context for the caller.",
)
def copilot_clear(
    payload: Optional[CopilotClearRequest] = None,
    current_user: User = Depends(get_current_active_user),
):
    session_id = payload.session_id if payload else None
    res = copilot_service.clear_session(session_id, current_user)
    return CopilotClearResponse(status=res["status"], message=res["message"])


# ============================================================================
# PHASE 7 - STEP 4: OPERATIONAL INSIGHTS & GENERATIVE EMAIL DRAFTER
# ============================================================================

@router.get(
    "/insights",
    response_model=OperationalInsightsResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve Role-Based Operational Insights",
    description="Computes factual operational metrics directly from SQLite records with strict RBAC boundary enforcement.",
)
def get_operational_insights(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return insights_service.get_insights(db, current_user)


@router.post(
    "/email-draft",
    response_model=EmailDraftGenerateResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate AI-Assisted Corporate Email Draft",
    description="Generates an editable email draft grounded strictly in verified database records. Never auto-sends.",
)
def generate_email_draft(
    payload: EmailDraftGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return drafter_service.generate_draft(db, payload, current_user)
