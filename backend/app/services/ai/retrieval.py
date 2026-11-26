import math
import re
from typing import List, Tuple, Optional
from collections import Counter
from app.services.ai.chunking import PolicyChunk


STOP_WORDS = {
    "what", "is", "the", "a", "an", "and", "or", "in", "on", "of", "to", "for",
    "with", "at", "by", "from", "as", "about", "how", "many", "much", "can", "i",
    "do", "does", "are", "we", "my", "your", "policy", "corporate", "company",
    "guidelines", "rules", "rule", "tell", "me"
}


def tokenize(text: str, filter_stopwords: bool = False) -> List[str]:
    """Tokenize and normalize text into clean alphanumeric words and bigrams."""
    raw_words = re.findall(r"\b[a-zA-Z0-9_\-]{2,}\b", text.lower())
    words = [w for w in raw_words if w not in STOP_WORDS] if filter_stopwords else raw_words
    bigrams = [f"{words[i]}_{words[i+1]}" for i in range(len(words) - 1)]
    return words + bigrams


class LexicalPolicyRetriever:
    """
    Lexical document retrieval engine for corporate HR policies.
    Indexes policy chunks using BM25 and TF-IDF term-frequency models.
    Operates completely in-memory with zero network or external dependencies.
    """

    def __init__(self, chunks: List[PolicyChunk]):
        self.chunks = chunks
        self.num_docs = len(chunks)
        self.doc_tokens: List[List[str]] = [tokenize(f"{c.policy_title} {c.section} {c.text}", filter_stopwords=False) for c in chunks]
        self.doc_lengths: List[int] = [len(tokens) for tokens in self.doc_tokens]
        self.avg_doc_len = sum(self.doc_lengths) / max(self.num_docs, 1)

        # Inverted index: term -> document frequency (count of chunks containing term)
        self.doc_freq: Counter = Counter()
        for tokens in self.doc_tokens:
            unique_terms = set(tokens)
            for t in unique_terms:
                self.doc_freq[t] += 1

    def compute_bm25_score(
        self, query_tokens: List[str], doc_idx: int, k1: float = 1.5, b: float = 0.75
    ) -> float:
        """Compute BM25 relevance score for a document chunk."""
        tokens = self.doc_tokens[doc_idx]
        doc_len = self.doc_lengths[doc_idx]
        term_counts = Counter(tokens)
        score = 0.0

        for q_term in query_tokens:
            if q_term not in term_counts:
                continue
            df = self.doc_freq.get(q_term, 0)
            idf = math.log((self.num_docs - df + 0.5) / (df + 0.5) + 1.0)
            tf = term_counts[q_term]
            num = tf * (k1 + 1.0)
            denom = tf + k1 * (1.0 - b + b * (doc_len / max(self.avg_doc_len, 1.0)))
            score += max(idf, 0.1) * (num / denom)

        return score

    def search(
        self,
        query: str,
        category: Optional[str] = None,
        top_k: int = 3,
        min_score_threshold: float = 0.30,
    ) -> List[Tuple[PolicyChunk, float]]:
        """
        Retrieves top-k most semantically relevant policy chunks for a query.
        Returns list of (PolicyChunk, normalized_score).
        """
        if not self.chunks or not query.strip():
            return []

        # Extract content query tokens without generic stopwords
        q_tokens = tokenize(query, filter_stopwords=True)
        if not q_tokens:
            # Fallback to un-filtered if query consists solely of stopwords
            q_tokens = tokenize(query, filter_stopwords=False)
            if not q_tokens:
                return []

        scored_chunks: List[Tuple[PolicyChunk, float]] = []

        for idx, chunk in enumerate(self.chunks):
            # Optional category filter
            if category and chunk.category.upper() != category.upper():
                continue

            raw_score = self.compute_bm25_score(q_tokens, idx)

            # Boost specific section and title matches for significant query words
            section_lower = chunk.section.lower()
            title_lower = chunk.policy_title.lower()
            for w in q_tokens:
                if len(w) > 3:
                    if w in section_lower:
                        raw_score += 2.0  # Strong boost for section header match (e.g. Carryover)
                    elif w in title_lower:
                        raw_score += 0.8

            if raw_score >= min_score_threshold:
                scored_chunks.append((chunk, raw_score))

        # Sort by score descending
        scored_chunks.sort(key=lambda x: x[1], reverse=True)

        if not scored_chunks:
            return []

        max_score = scored_chunks[0][1]
        results: List[Tuple[PolicyChunk, float]] = []
        for c, s in scored_chunks[:top_k]:
            normalized = round(min(s / max(max_score, 1.0), 1.0), 3)
            results.append((c, normalized))

        return results


# Backward compatibility alias
SemanticPolicyRetriever = LexicalPolicyRetriever
