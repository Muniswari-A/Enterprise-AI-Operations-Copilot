from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from abc import ABC, abstractmethod


@dataclass
class LLMMessage:
    role: str  # "system", "user", "assistant"
    content: str


@dataclass
class LLMResponse:
    content: str
    model: str
    provider: str
    is_mock: bool = False
    usage: Dict[str, int] = field(default_factory=lambda: {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})
    raw_response: Optional[Dict[str, Any]] = None


@dataclass
class ProviderHealth:
    status: str  # "healthy", "unreachable", "error", "misconfigured"
    provider: str
    model: str
    is_mock: bool
    details: str
    latency_ms: Optional[float] = None
    available_models: List[str] = field(default_factory=list)


class BaseLLMProvider(ABC):
    """Abstract base class for all AI LLM Providers."""

    def __init__(self, model_name: str, timeout: float = 30.0):
        self.model_name = model_name
        self.timeout = timeout

    @abstractmethod
    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        """Generate a single completion for a prompt."""
        pass

    @abstractmethod
    def generate_chat(
        self,
        messages: List[LLMMessage],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        """Generate a chat response from a conversation thread."""
        pass

    @abstractmethod
    def health_check(self) -> ProviderHealth:
        """Check connection health and model availability."""
        pass
