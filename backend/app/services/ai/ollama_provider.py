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


class OllamaProvider(BaseLLMProvider):
    """
    Local LLM Provider communicating with Ollama REST API.
    Does not require external API keys or outbound internet access.
    """

    def __init__(self, base_url: str = "http://localhost:11434", model_name: str = "llama3.2", timeout: float = 30.0):
        super().__init__(model_name=model_name, timeout=timeout)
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
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model_name,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": {},
        }
        if temperature is not None:
            payload["options"]["temperature"] = temperature
        if max_tokens is not None:
            payload["options"]["num_predict"] = max_tokens

        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(url, json=payload)
                if res.status_code == 404:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail=f"Ollama model '{self.model_name}' not found. Please pull it with: ollama pull {self.model_name}",
                    )
                res.raise_for_status()
                data = res.json()

            message = data.get("message", {})
            content = message.get("content", "").strip()

            prompt_tokens = data.get("prompt_eval_count", 0)
            completion_tokens = data.get("eval_count", 0)

            return LLMResponse(
                content=content,
                model=self.model_name,
                provider="ollama",
                is_mock=False,
                usage={
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                },
                raw_response=data,
            )

        except httpx.ConnectError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Unable to connect to Ollama at {self.base_url}. Ensure the Ollama daemon is running.",
            )
        except httpx.TimeoutException:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail=f"Ollama request timed out after {self.timeout}s.",
            )
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Ollama generation error: {str(e)}",
            )

    def health_check(self) -> ProviderHealth:
        url = f"{self.base_url}/api/tags"
        start_time = time.time()
        try:
            with httpx.Client(timeout=5.0) as client:
                res = client.get(url)
                latency_ms = round((time.time() - start_time) * 1000, 2)
                if res.status_code == 200:
                    data = res.json()
                    models = [m.get("name") for m in data.get("models", [])]
                    model_found = any(self.model_name in m for m in models)
                    status_text = "healthy" if model_found else "model_missing"
                    details = (
                        f"Connected to Ollama successfully. Target model '{self.model_name}' is available."
                        if model_found
                        else f"Connected to Ollama, but target model '{self.model_name}' is not pulled yet."
                    )
                    return ProviderHealth(
                        status=status_text,
                        provider="ollama",
                        model=self.model_name,
                        is_mock=False,
                        details=details,
                        latency_ms=latency_ms,
                        available_models=models,
                    )
                return ProviderHealth(
                    status="error",
                    provider="ollama",
                    model=self.model_name,
                    is_mock=False,
                    details=f"Ollama returned HTTP {res.status_code}: {res.text}",
                    latency_ms=latency_ms,
                )
        except httpx.ConnectError:
            return ProviderHealth(
                status="unreachable",
                provider="ollama",
                model=self.model_name,
                is_mock=False,
                details=f"Ollama service unreachable at {self.base_url}.",
            )
        except Exception as e:
            return ProviderHealth(
                status="error",
                provider="ollama",
                model=self.model_name,
                is_mock=False,
                details=f"Ollama health check error: {str(e)}",
            )
