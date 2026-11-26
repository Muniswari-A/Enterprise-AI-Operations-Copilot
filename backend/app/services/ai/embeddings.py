import math
from typing import List, Tuple, Optional, Callable
import httpx

from app.services.ai.chunking import PolicyChunk
from app.services.ai.retrieval import LexicalPolicyRetriever


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Calculates cosine similarity between two float vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot_product = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(0.0, min(dot_product / (norm_a * norm_b), 1.0))


class OllamaEmbeddingProvider:
    """
    Native Ollama Embedding Provider.
    Generates dense vector embeddings via Ollama `/api/embed` or `/api/embeddings` REST endpoints.
    Requires zero third-party vector dependencies.
    """

    def __init__(self, base_url: str = "http://localhost:11434", model_name: str = "llama3.2", timeout: float = 15.0):
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.timeout = timeout

    def get_embedding(self, text: str) -> Optional[List[float]]:
        """Generates embedding vector for a single text string."""
        vectors = self.get_embeddings([text])
        return vectors[0] if vectors else None

    def get_embeddings(self, texts: List[str]) -> Optional[List[List[float]]]:
        """Generates embedding vectors for a list of texts."""
        if not texts:
            return []

        # Try Ollama v0.1.34+ /api/embed endpoint first
        url_embed = f"{self.base_url}/api/embed"
        payload_embed = {
            "model": self.model_name,
            "input": texts,
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(url_embed, json=payload_embed)
                if res.status_code == 200:
                    data = res.json()
                    embeddings = data.get("embeddings", [])
                    if embeddings and len(embeddings) == len(texts):
                        return embeddings

                # Fallback to legacy Ollama /api/embeddings endpoint (per-string)
                url_legacy = f"{self.base_url}/api/embeddings"
                legacy_embeddings = []
                for t in texts:
                    res_leg = client.post(url_legacy, json={"model": self.model_name, "prompt": t})
                    if res_leg.status_code == 200:
                        legacy_embeddings.append(res_leg.json().get("embedding", []))
                    else:
                        return None
                return legacy_embeddings if len(legacy_embeddings) == len(texts) else None
        except Exception:
            return None


class HybridPolicyRetriever:
    """
    Dual-strategy policy retriever:
    1. Tries semantic embedding-based cosine similarity retrieval via Ollama.
    2. Gracefully falls back to BM25/TF-IDF lexical retrieval if Ollama embeddings are unavailable,
       offline, or fail.
    """

    def __init__(
        self,
        chunks: List[PolicyChunk],
        embedding_provider: Optional[OllamaEmbeddingProvider] = None,
        custom_embedder: Optional[Callable[[List[str]], Optional[List[List[float]]]]] = None,
    ):
        self.chunks = chunks
        self.embedding_provider = embedding_provider
        self.custom_embedder = custom_embedder
        self.lexical_retriever = LexicalPolicyRetriever(chunks)
        self.chunk_embeddings: Optional[List[List[float]]] = None
        self._embeddings_initialized = False

    def _ensure_embeddings(self) -> bool:
        """Attempts to precompute dense embeddings for all indexed policy chunks."""
        if self._embeddings_initialized:
            return self.chunk_embeddings is not None

        self._embeddings_initialized = True
        texts = [f"{c.policy_title} - {c.section}: {c.text}" for c in self.chunks]

        if self.custom_embedder:
            try:
                self.chunk_embeddings = self.custom_embedder(texts)
                return self.chunk_embeddings is not None and len(self.chunk_embeddings) == len(self.chunks)
            except Exception:
                self.chunk_embeddings = None
                return False

        if self.embedding_provider:
            try:
                self.chunk_embeddings = self.embedding_provider.get_embeddings(texts)
                return self.chunk_embeddings is not None and len(self.chunk_embeddings) == len(self.chunks)
            except Exception:
                self.chunk_embeddings = None
                return False

        return False

    def search(
        self,
        query: str,
        category: Optional[str] = None,
        top_k: int = 3,
        min_score_threshold: float = 0.30,
    ) -> Tuple[List[Tuple[PolicyChunk, float]], str]:
        """
        Executes semantic embedding search with automatic lexical BM25 fallback.
        Returns: (results_list, retrieval_method_used: 'embedding' | 'lexical_bm25_fallback')
        """
        # Strategy 1: Attempt Dense Embedding Cosine Retrieval
        if self._ensure_embeddings() and self.chunk_embeddings:
            try:
                query_vec = None
                if self.custom_embedder:
                    res = self.custom_embedder([query])
                    query_vec = res[0] if res else None
                elif self.embedding_provider:
                    query_vec = self.embedding_provider.get_embedding(query)

                if query_vec:
                    scored_chunks: List[Tuple[PolicyChunk, float]] = []
                    for idx, chunk in enumerate(self.chunks):
                        if category and chunk.category.upper() != category.upper():
                            continue
                        chunk_vec = self.chunk_embeddings[idx]
                        score = cosine_similarity(query_vec, chunk_vec)
                        if score >= min_score_threshold:
                            scored_chunks.append((chunk, round(score, 3)))

                    scored_chunks.sort(key=lambda x: x[1], reverse=True)
                    if scored_chunks:
                        return scored_chunks[:top_k], "embedding"
            except Exception:
                pass  # Fall through to lexical fallback

        # Strategy 2: Graceful Fallback to BM25 Lexical Retrieval
        lexical_results = self.lexical_retriever.search(
            query=query,
            category=category,
            top_k=top_k,
            min_score_threshold=min_score_threshold,
        )
        return lexical_results, "lexical_bm25_fallback"
