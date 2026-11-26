from app.services.ai.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMResponse,
    ProviderHealth,
)
from app.services.ai.ollama_provider import OllamaProvider
from app.services.ai.openai_provider import OpenAIProvider
from app.services.ai.mock_provider import MockProvider
from app.services.ai.prompts import (
    COPILOT_CORE_SYSTEM_PROMPT,
    HR_POLICY_SYSTEM_PROMPT,
    EMAIL_ASSISTANT_SYSTEM_PROMPT,
    INSIGHTS_SYSTEM_PROMPT,
    build_security_context,
)
from app.services.ai.llm_service import LLMService, llm_service

__all__ = [
    "BaseLLMProvider",
    "LLMMessage",
    "LLMResponse",
    "ProviderHealth",
    "OllamaProvider",
    "OpenAIProvider",
    "MockProvider",
    "COPILOT_CORE_SYSTEM_PROMPT",
    "HR_POLICY_SYSTEM_PROMPT",
    "EMAIL_ASSISTANT_SYSTEM_PROMPT",
    "INSIGHTS_SYSTEM_PROMPT",
    "build_security_context",
    "LLMService",
    "llm_service",
]
