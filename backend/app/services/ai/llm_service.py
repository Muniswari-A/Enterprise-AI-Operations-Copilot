from typing import List, Optional
from app.core.config import get_settings
from app.models.user import User
from app.models.employee import Employee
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
    build_security_context,
)


class LLMService:
    """
    Centralized facade orchestrating AI operations across providers.
    Enforces security context injection, provider routing, and connection health monitoring.
    """

    def __init__(self):
        self._provider: Optional[BaseLLMProvider] = None
        self._override_provider: Optional[BaseLLMProvider] = None

    def get_provider(self) -> BaseLLMProvider:
        """Dynamically instantiates or returns the configured LLM provider."""
        if self._override_provider is not None:
            return self._override_provider

        settings = get_settings()
        provider_type = (settings.AI_PROVIDER or "mock").strip().lower()

        if self._provider is not None:
            # Check if provider type or model matches
            if self._provider.model_name == settings.AI_MODEL_NAME:
                if provider_type == "ollama" and isinstance(self._provider, OllamaProvider):
                    return self._provider
                if provider_type == "openai" and isinstance(self._provider, OpenAIProvider):
                    return self._provider
                if provider_type == "mock" and isinstance(self._provider, MockProvider):
                    return self._provider

        if provider_type == "ollama":
            self._provider = OllamaProvider(
                base_url=settings.OLLAMA_BASE_URL,
                model_name=settings.AI_MODEL_NAME,
                timeout=settings.AI_TIMEOUT_SECONDS,
            )
        elif provider_type == "openai":
            self._provider = OpenAIProvider(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model_name=settings.AI_MODEL_NAME,
                timeout=settings.AI_TIMEOUT_SECONDS,
            )
        else:
            self._provider = MockProvider(
                model_name=settings.AI_MODEL_NAME,
                timeout=settings.AI_TIMEOUT_SECONDS,
            )

        return self._provider

    def set_provider(self, provider: Optional[BaseLLMProvider]) -> None:
        """Allows testing harnesses to inject specific provider instances."""
        self._override_provider = provider
        self._provider = provider

    def health_check(self) -> ProviderHealth:
        """Executes a diagnostic health check on the active provider."""
        provider = self.get_provider()
        return provider.health_check()

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        user: Optional[User] = None,
        employee: Optional[Employee] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        """
        Generates a completion with mandatory security context injection.
        """
        provider = self.get_provider()
        settings = get_settings()

        effective_temp = temperature if temperature is not None else settings.AI_TEMPERATURE
        effective_max = max_tokens if max_tokens is not None else settings.AI_MAX_TOKENS

        base_system = system_prompt or COPILOT_CORE_SYSTEM_PROMPT
        if user:
            security_ctx = build_security_context(user, employee)
            full_system = f"{base_system}\n\n{security_ctx}"
        else:
            full_system = base_system

        return provider.generate(
            prompt=prompt,
            system_prompt=full_system,
            temperature=effective_temp,
            max_tokens=effective_max,
        )

    def generate_chat(
        self,
        messages: List[LLMMessage],
        system_prompt: Optional[str] = None,
        user: Optional[User] = None,
        employee: Optional[Employee] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        """
        Generates a chat completion with conversational message thread and security context.
        """
        provider = self.get_provider()
        settings = get_settings()

        effective_temp = temperature if temperature is not None else settings.AI_TEMPERATURE
        effective_max = max_tokens if max_tokens is not None else settings.AI_MAX_TOKENS

        # Prepare messages thread
        base_system = system_prompt or COPILOT_CORE_SYSTEM_PROMPT
        if user:
            security_ctx = build_security_context(user, employee)
            full_system = f"{base_system}\n\n{security_ctx}"
        else:
            full_system = base_system

        full_thread: List[LLMMessage] = [LLMMessage(role="system", content=full_system)]
        for m in messages:
            if m.role != "system":
                full_thread.append(m)

        return provider.generate_chat(
            messages=full_thread,
            temperature=effective_temp,
            max_tokens=effective_max,
        )


llm_service = LLMService()
