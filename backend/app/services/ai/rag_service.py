from typing import List, Optional, Tuple, Callable
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.hr import HRPolicy
from app.models.user import User
from app.schemas.ai import PolicyCitation, PolicyQueryResponse
from app.services.ai.chunking import chunk_policy, PolicyChunk
from app.services.ai.embeddings import HybridPolicyRetriever, OllamaEmbeddingProvider
from app.services.ai.prompts import HR_POLICY_SYSTEM_PROMPT
from app.services.ai.llm_service import llm_service


class HRPoliciesRAGService:
    """
    RAG Service for Enterprise HR Policies.
    Supports embedding-based semantic retrieval via Ollama with automatic fallback
    to BM25 lexical retrieval. Answers are strictly grounded in database records.
    """

    def __init__(self):
        self.custom_embedder: Optional[Callable[[List[str]], Optional[List[List[float]]]]] = None

    def set_custom_embedder(self, embedder: Optional[Callable[[List[str]], Optional[List[List[float]]]]]) -> None:
        """Allows tests to inject mock embeddings for testing embedding vector cosine search."""
        self.custom_embedder = embedder

    def query_policies(
        self,
        db: Session,
        question: str,
        category: Optional[str] = None,
        top_k: int = 3,
        current_user: Optional[User] = None,
    ) -> PolicyQueryResponse:
        active_policies = (
            db.query(HRPolicy)
            .filter(HRPolicy.is_active == True)
            .all()
        )

        provider = llm_service.get_provider()
        settings = get_settings()

        if not active_policies:
            return PolicyQueryResponse(
                question=question,
                answer="The requested policy information could not be found because no active company HR policies are currently published. Please consult HR Operations.",
                found=False,
                citations=[],
                retrieved_chunks_count=0,
                retrieval_method="none",
                model=provider.model_name,
                provider=getattr(provider, "provider_name", "mock"),
                is_mock=getattr(provider, "is_mock", False) if hasattr(provider, "is_mock") else False,
            )

        all_chunks: List[PolicyChunk] = []
        for policy in active_policies:
            policy_chunks = chunk_policy(policy)
            all_chunks.extend(policy_chunks)

        if not all_chunks:
            return PolicyQueryResponse(
                question=question,
                answer="No readable policy sections found in active company policies. Please contact HR Operations.",
                found=False,
                citations=[],
                retrieved_chunks_count=0,
                retrieval_method="none",
                model=provider.model_name,
                provider=getattr(provider, "provider_name", "mock"),
                is_mock=getattr(provider, "is_mock", False) if hasattr(provider, "is_mock") else False,
            )

        # Configure embedding provider if configured
        ollama_embedder = None
        if settings.AI_PROVIDER.lower() == "ollama":
            ollama_embedder = OllamaEmbeddingProvider(
                base_url=settings.OLLAMA_BASE_URL,
                model_name=settings.AI_MODEL_NAME,
            )

        retriever = HybridPolicyRetriever(
            chunks=all_chunks,
            embedding_provider=ollama_embedder,
            custom_embedder=self.custom_embedder,
        )

        results, retrieval_method = retriever.search(
            query=question,
            category=category,
            top_k=top_k,
            min_score_threshold=0.20,
        )

        if not results:
            return PolicyQueryResponse(
                question=question,
                answer="The requested policy information could not be found in active company HR policies. Please contact HR Operations for formal guidance.",
                found=False,
                citations=[],
                retrieved_chunks_count=0,
                retrieval_method=retrieval_method,
                model=provider.model_name,
                provider=getattr(provider, "provider_name", "mock"),
                is_mock=getattr(provider, "is_mock", False) if hasattr(provider, "is_mock") else False,
            )

        citations: List[PolicyCitation] = []
        excerpts_text_parts: List[str] = []

        for idx, (chunk, score) in enumerate(results, start=1):
            citations.append(
                PolicyCitation(
                    policy_id=chunk.policy_id,
                    policy_title=chunk.policy_title,
                    policy_code=chunk.policy_code,
                    category=chunk.category,
                    section=chunk.section,
                    excerpt=chunk.text[:300] + ("..." if len(chunk.text) > 300 else ""),
                    relevance_score=score,
                )
            )
            excerpts_text_parts.append(
                f'[Source {idx}] Policy: "{chunk.policy_title}" ({chunk.policy_code}) | Section: {chunk.section}\n'
                f"Excerpt:\n{chunk.text}"
            )

        context_block = "\n\n".join(excerpts_text_parts)
        user_prompt = (
            f"--- OFFICIAL RETRIEVED HR POLICY EXCERPTS ---\n"
            f"{context_block}\n"
            f"-----------------------------------------------\n\n"
            f"User Question: {question}\n\n"
            f"Instructions:\n"
            f"Answer the user's question directly and factually using ONLY the provided policy excerpts above.\n"
            f"Reference the specific policy title and section name in your explanation.\n"
            f"Do not assume, invent, or extrapolate any company policies not explicitly stated in the excerpts.\n"
            f"Note: You are an informational assistant and cannot approve leaves, alter records, or execute HR changes."
        )

        employee = current_user.employee if current_user else None
        llm_res = llm_service.generate(
            prompt=user_prompt,
            system_prompt=HR_POLICY_SYSTEM_PROMPT,
            user=current_user,
            employee=employee,
        )

        return PolicyQueryResponse(
            question=question,
            answer=llm_res.content,
            found=True,
            citations=citations,
            retrieved_chunks_count=len(citations),
            retrieval_method=retrieval_method,
            model=llm_res.model,
            provider=llm_res.provider,
            is_mock=llm_res.is_mock,
        )


rag_service = HRPoliciesRAGService()
