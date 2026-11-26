from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class AIHealthResponse(BaseModel):
    status: str = Field(..., description="Provider health status: healthy, unreachable, error, misconfigured")
    provider: str = Field(..., description="Active provider type: ollama, openai, mock")
    model: str = Field(..., description="Configured model name")
    is_mock: bool = Field(..., description="True if operating in mock test mode")
    details: str = Field(..., description="Diagnostic status details")
    latency_ms: Optional[float] = Field(None, description="Health check latency in milliseconds")
    available_models: List[str] = Field(default_factory=list, description="List of detected available models")


class AIMessageSchema(BaseModel):
    role: str = Field(..., description="Message role: system, user, assistant")
    content: str = Field(..., min_length=1, max_length=10000, description="Message content")


class AIGenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=5000, description="User prompt or question")
    system_prompt: Optional[str] = Field(None, max_length=2000, description="Optional custom system prompt")
    temperature: Optional[float] = Field(None, ge=0.0, le=1.0, description="Sampling temperature")
    max_tokens: Optional[int] = Field(None, ge=1, le=4096, description="Max tokens to generate")


class AIChatRequest(BaseModel):
    messages: List[AIMessageSchema] = Field(..., min_length=1, description="Conversation history thread")
    system_prompt: Optional[str] = Field(None, max_length=2000, description="Optional custom system prompt")
    temperature: Optional[float] = Field(None, ge=0.0, le=1.0, description="Sampling temperature")
    max_tokens: Optional[int] = Field(None, ge=1, le=4096, description="Max tokens to generate")


class AIResponseSchema(BaseModel):
    content: str = Field(..., description="Generated text content")
    model: str = Field(..., description="Model used for generation")
    provider: str = Field(..., description="Provider name")
    is_mock: bool = Field(..., description="Explicit indicator if response is mock-generated")
    usage: Dict[str, int] = Field(default_factory=dict, description="Token consumption usage statistics")


# ==========================================
# HR POLICY RAG SCHEMAS
# ==========================================

class PolicyCitation(BaseModel):
    policy_id: int = Field(..., description="Database ID of the cited policy")
    policy_title: str = Field(..., description="Official title of the policy")
    policy_code: str = Field(..., description="Unique code of the policy (e.g. POL-LEAVE-01)")
    category: str = Field(..., description="Policy category")
    section: str = Field(..., description="Specific section or clause header")
    excerpt: str = Field(..., description="Relevant text excerpt from the policy chunk")
    relevance_score: float = Field(..., description="Normalized semantic relevance score (0.0 - 1.0)")


class PolicyQueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000, description="Natural language question about company HR policies")
    category: Optional[str] = Field(None, max_length=100, description="Optional category filter (e.g. LEAVE, CONDUCT, ATTENDANCE)")
    top_k: int = Field(default=3, ge=1, le=10, description="Maximum number of relevant policy chunks to retrieve")


class PolicyQueryResponse(BaseModel):
    question: str = Field(..., description="The original user question")
    answer: str = Field(..., description="Grounded answer synthesized from retrieved policies")
    found: bool = Field(..., description="True if relevant company policy was retrieved and answered")
    citations: List[PolicyCitation] = Field(default_factory=list, description="Verified policy citations")
    retrieved_chunks_count: int = Field(..., description="Count of retrieved chunks used for synthesis")
    retrieval_method: str = Field(default="lexical_bm25", description="Retrieval strategy used: embedding or lexical_bm25_fallback")
    model: str = Field(..., description="Model used for generation")
    provider: str = Field(..., description="Provider name")
    is_mock: bool = Field(..., description="True if mock-generated")

