import time
from typing import List, Optional, Dict, Any
import httpx
from fastapi import HTTPException, status

from app.services.ai.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMResponse,
    ProviderHealth,
)


class OpenAIProvider(BaseLLMProvider):
    """
    OpenAI-Compatible LLM Provider.
    Supports OpenAI, Groq, Mistral, vLLM, DeepSeek, LocalAI, and any standard `/v1/chat/completions` API.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.openai.com/v1",
        model_name: str = "gpt-4o-mini",
        timeout: float = 30.0,
    ):
        super().__init__(model_name=model_name, timeout=timeout)
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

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
        if not self.api_key and "api.openai.com" in self.base_url:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="OpenAI API key is not configured. Set OPENAI_API_KEY in .env.",
            )

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
        }
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(url, headers=headers, json=payload)
                if res.status_code == 401:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Invalid OpenAI API key. Please check your credentials.",
                    )
                if res.status_code == 429:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="OpenAI rate limit or quota exceeded.",
                    )
                res.raise_for_status()
                data = res.json()

            choices = data.get("choices", [])
            if not choices:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="OpenAI returned empty completion choices.",
                )

            content = choices[0].get("message", {}).get("content", "").strip()
            raw_usage = data.get("usage", {})

            return LLMResponse(
                content=content,
                model=data.get("model", self.model_name),
                provider="openai",
                is_mock=False,
                usage={
                    "prompt_tokens": raw_usage.get("prompt_tokens", 0),
                    "completion_tokens": raw_usage.get("completion_tokens", 0),
                    "total_tokens": raw_usage.get("total_tokens", 0),
                },
                raw_response=data,
            )

        except httpx.ConnectError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Unable to connect to OpenAI-compatible endpoint at {self.base_url}.",
            )
        except httpx.TimeoutException:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail=f"OpenAI request timed out after {self.timeout}s.",
            )
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"OpenAI completion error: {str(e)}",
            )

    def health_check(self) -> ProviderHealth:
        if not self.api_key and "api.openai.com" in self.base_url:
            return ProviderHealth(
                status="misconfigured",
                provider="openai",
                model=self.model_name,
                is_mock=False,
                details="OPENAI_API_KEY is not set in configuration.",
            )

        url = f"{self.base_url}/models"
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        start_time = time.time()
        try:
            with httpx.Client(timeout=5.0) as client:
                res = client.get(url, headers=headers)
                latency_ms = round((time.time() - start_time) * 1000, 2)
                if res.status_code == 200:
                    data = res.json()
                    models = [m.get("id") for m in data.get("data", [])]
                    return ProviderHealth(
                        status="healthy",
                        provider="openai",
                        model=self.model_name,
                        is_mock=False,
                        details=f"Connected to OpenAI-compatible endpoint ({self.base_url}) successfully.",
                        latency_ms=latency_ms,
                        available_models=models[:10],
                    )
                return ProviderHealth(
                    status="error",
                    provider="openai",
                    model=self.model_name,
                    is_mock=False,
                    details=f"Endpoint returned HTTP {res.status_code}: {res.text}",
                    latency_ms=latency_ms,
                )
        except httpx.ConnectError:
            return ProviderHealth(
                status="unreachable",
                provider="openai",
                model=self.model_name,
                is_mock=False,
                details=f"OpenAI endpoint unreachable at {self.base_url}.",
            )
        except Exception as e:
            return ProviderHealth(
                status="error",
                provider="openai",
                model=self.model_name,
                is_mock=False,
                details=f"OpenAI health check error: {str(e)}",
            )
