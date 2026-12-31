from typing import Protocol

from pydantic import BaseModel

from app.retrieval import SearchHit


class Citation(BaseModel):
    chunk_id: str
    doc_id: str
    source_code: str
    title: str
    snippet: str
    score: float


class QueryAnswer(BaseModel):
    query: str
    answer: str
    citations: list[Citation]
    cached: bool = False


class AnswerGenerator(Protocol):
    def generate(self, query: str, hits: list[SearchHit]) -> QueryAnswer: ...


class DeterministicPolicyAnswerer:
    """Synthesizes a grounded answer with clause citations from retrieved policy chunks."""

    def generate(self, query: str, hits: list[SearchHit]) -> QueryAnswer:
        if not hits:
            return QueryAnswer(
                query=query,
                answer="No matching credit policy or regulatory clauses were found.",
                citations=[],
            )

        citations = [
            Citation(
                chunk_id=h.chunk_id,
                doc_id=h.doc_id,
                source_code=h.source_code,
                title=h.title,
                snippet=h.content[:180],
                score=h.rerank_score,
            )
            for h in hits
        ]
        summary_parts = [f"[{c.source_code}] {c.snippet}" for c in citations[:2]]
        answer = " ".join(summary_parts)
        return QueryAnswer(query=query, answer=answer, citations=citations)
