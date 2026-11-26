import re
from dataclasses import dataclass
from typing import List, Optional
from app.models.hr import HRPolicy


@dataclass
class PolicyChunk:
    policy_id: int
    policy_title: str
    policy_code: str
    category: str
    section: str
    chunk_index: int
    text: str


def chunk_policy(policy: HRPolicy, max_chunk_chars: int = 500, overlap_chars: int = 50) -> List[PolicyChunk]:
    """
    Chunks an HRPolicy document into semantically coherent segments,
    preserving section headers (e.g. ## Section 2: Notice Period).
    """
    if not policy.content:
        return []

    chunks: List[PolicyChunk] = []
    lines = policy.content.split("\n")
    
    current_section = "General"
    current_block: List[str] = []
    current_len = 0
    chunk_idx = 0

    def flush_block():
        nonlocal chunk_idx, current_len
        if current_block:
            combined_text = "\n".join(current_block).strip()
            if combined_text:
                chunks.append(
                    PolicyChunk(
                        policy_id=policy.id,
                        policy_title=policy.title,
                        policy_code=policy.code,
                        category=policy.category,
                        section=current_section,
                        chunk_index=chunk_idx,
                        text=combined_text,
                    )
                )
                chunk_idx += 1
            current_block.clear()
            current_len = 0

    header_pattern = re.compile(r"^(#{1,4})\s+(.+)$")

    for line in lines:
        stripped = line.strip()
        match = header_pattern.match(stripped)

        if match:
            # Section boundary: flush accumulated block
            flush_block()
            current_section = match.group(2).strip()
            continue

        if not stripped:
            # Paragraph separator: if block is sufficiently large, flush it
            if current_len >= max_chunk_chars:
                flush_block()
            continue

        line_len = len(stripped)
        if current_len + line_len > max_chunk_chars and current_block:
            flush_block()

        current_block.append(stripped)
        current_len += line_len + 1

    flush_block()

    # Fallback: if document had no headers/paragraphs, chunk purely by length
    if not chunks and policy.content.strip():
        raw = policy.content.strip()
        start = 0
        while start < len(raw):
            end = min(start + max_chunk_chars, len(raw))
            chunks.append(
                PolicyChunk(
                    policy_id=policy.id,
                    policy_title=policy.title,
                    policy_code=policy.code,
                    category=policy.category,
                    section="General",
                    chunk_index=len(chunks),
                    text=raw[start:end],
                )
            )
            start += max_chunk_chars - overlap_chars

    return chunks
