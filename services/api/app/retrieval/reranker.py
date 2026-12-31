import re
from typing import Protocol

from pydantic import BaseModel

_WORD_RE = re.compile(r"[a-z0-9]+(?:[.\-/][a-z0-9]+)*")


class SearchHit(BaseModel):
    chunk_id: str
    doc_id: str
    source_code: str
    title: str
    content: str
    vector_score: float = 0.0
    lexical_score: float = 0.0
    rrf_score: float = 0.0
    rerank_score: float = 0.0


class Reranker(Protocol):
    def rerank(self, query: str, hits: list[SearchHit]) -> list[SearchHit]: ...


def reciprocal_rank_fusion(
    vector_hits: list[SearchHit],
    lexical_hits: list[SearchHit],
    k: int = 60,
) -> list[SearchHit]:
    """Merge dense and lexical rankings via Reciprocal Rank Fusion (RRF)."""
    merged: dict[str, SearchHit] = {}

    for rank, hit in enumerate(vector_hits, start=1):
        current = merged.get(hit.chunk_id)
        if current is None:
            current = hit.model_copy()
            merged[hit.chunk_id] = current
        else:
            current.vector_score = max(current.vector_score, hit.vector_score)
        current.rrf_score += 1.0 / (k + rank)

    for rank, hit in enumerate(lexical_hits, start=1):
        current = merged.get(hit.chunk_id)
        if current is None:
            current = hit.model_copy()
            merged[hit.chunk_id] = current
        else:
            current.lexical_score = max(current.lexical_score, hit.lexical_score)
        current.rrf_score += 1.0 / (k + rank)

    return sorted(merged.values(), key=lambda h: h.rrf_score, reverse=True)


class TokenOverlapReranker:
    """Scores fused candidates by exact regulatory code match and query term coverage."""

    def rerank(self, query: str, hits: list[SearchHit]) -> list[SearchHit]:
        query_terms = set(_WORD_RE.findall(query.lower()))
        if not query_terms:
            return hits

        reranked: list[SearchHit] = []
        for hit in hits:
            haystack = f"{hit.source_code} {hit.title} {hit.content}".lower()
            doc_terms = set(_WORD_RE.findall(haystack))
            overlap = len(query_terms & doc_terms) / len(query_terms)
            code_bonus = 0.25 if hit.source_code.lower() in query.lower() else 0.0
            score = hit.rrf_score + (0.5 * overlap) + code_bonus
            reranked.append(hit.model_copy(update={"rerank_score": round(score, 6)}))

        return sorted(reranked, key=lambda h: h.rerank_score, reverse=True)
