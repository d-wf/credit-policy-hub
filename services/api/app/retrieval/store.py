import math
import re
from typing import Protocol

import psycopg

from app.ingestion import DocumentChunk
from app.retrieval.reranker import SearchHit

_WORD_RE = re.compile(r"[a-z0-9]+")


class PolicyStore(Protocol):
    def upsert_chunks(self, chunks: list[DocumentChunk], embeddings: list[list[float]]) -> None: ...

    def vector_search(self, query_embedding: list[float], limit: int) -> list[SearchHit]: ...

    def lexical_search(self, query: str, limit: int) -> list[SearchHit]: ...


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class InMemoryPolicyStore:
    """In-memory hybrid store for unit tests and local runs without Postgres."""

    def __init__(self) -> None:
        self._rows: dict[str, tuple[DocumentChunk, list[float]]] = {}

    def upsert_chunks(self, chunks: list[DocumentChunk], embeddings: list[list[float]]) -> None:
        for chunk, emb in zip(chunks, embeddings, strict=True):
            self._rows[chunk.chunk_id] = (chunk, emb)

    def vector_search(self, query_embedding: list[float], limit: int) -> list[SearchHit]:
        scored: list[SearchHit] = []
        for chunk, emb in self._rows.values():
            sim = _cosine_similarity(query_embedding, emb)
            scored.append(
                SearchHit(
                    chunk_id=chunk.chunk_id,
                    doc_id=chunk.doc_id,
                    source_code=chunk.metadata.get("source_code", ""),
                    title=chunk.metadata.get("title", ""),
                    content=chunk.content,
                    vector_score=round(sim, 6),
                )
            )
        scored.sort(key=lambda h: h.vector_score, reverse=True)
        return scored[:limit]

    def lexical_search(self, query: str, limit: int) -> list[SearchHit]:
        q_terms = set(_WORD_RE.findall(query.lower()))
        if not q_terms:
            return []

        scored: list[SearchHit] = []
        for chunk, _ in self._rows.values():
            text = (
                f"{chunk.metadata.get('source_code', '')} "
                f"{chunk.metadata.get('title', '')} {chunk.content}"
            ).lower()
            d_terms = _WORD_RE.findall(text)
            if not d_terms:
                continue
            matches = sum(1 for t in q_terms if t in d_terms)
            if matches == 0:
                continue
            score = matches / len(q_terms)
            scored.append(
                SearchHit(
                    chunk_id=chunk.chunk_id,
                    doc_id=chunk.doc_id,
                    source_code=chunk.metadata.get("source_code", ""),
                    title=chunk.metadata.get("title", ""),
                    content=chunk.content,
                    lexical_score=round(score, 6),
                )
            )
        scored.sort(key=lambda h: h.lexical_score, reverse=True)
        return scored[:limit]


class PostgresPolicyStore:
    """PostgreSQL + pgvector + tsvector store."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn.replace("postgresql+psycopg://", "postgresql://")

    @staticmethod
    def _vec_literal(embedding: list[float]) -> str:
        return "[" + ",".join(f"{v:.6f}" for v in embedding) + "]"

    def upsert_chunks(self, chunks: list[DocumentChunk], embeddings: list[list[float]]) -> None:
        sql = """
            INSERT INTO policy_chunks (
                chunk_id, doc_id, chunk_index, source_code, title, version, content, embedding
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s::vector)
            ON CONFLICT (chunk_id) DO UPDATE SET
                content = EXCLUDED.content,
                embedding = EXCLUDED.embedding,
                version = EXCLUDED.version;
        """
        with psycopg.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                for chunk, emb in zip(chunks, embeddings, strict=True):
                    cur.execute(
                        sql,
                        (
                            chunk.chunk_id,
                            chunk.doc_id,
                            chunk.chunk_index,
                            chunk.metadata.get("source_code", ""),
                            chunk.metadata.get("title", ""),
                            chunk.metadata.get("version", "1.0"),
                            chunk.content,
                            self._vec_literal(emb),
                        ),
                    )
            conn.commit()

    def vector_search(self, query_embedding: list[float], limit: int) -> list[SearchHit]:
        vec = self._vec_literal(query_embedding)
        sql = """
            SELECT chunk_id, doc_id, source_code, title, content,
                   1 - (embedding <=> %s::vector) AS vector_score
            FROM policy_chunks
            ORDER BY embedding <=> %s::vector
            LIMIT %s;
        """
        with psycopg.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (vec, vec, limit))
                rows = cur.fetchall()
        return [
            SearchHit(
                chunk_id=r[0],
                doc_id=r[1],
                source_code=r[2],
                title=r[3],
                content=r[4],
                vector_score=float(r[5]),
            )
            for r in rows
        ]

    def lexical_search(self, query: str, limit: int) -> list[SearchHit]:
        sql = """
            SELECT chunk_id, doc_id, source_code, title, content,
                   ts_rank_cd(tsv, plainto_tsquery('simple', %s)) AS lexical_score
            FROM policy_chunks
            WHERE tsv @@ plainto_tsquery('simple', %s)
            ORDER BY lexical_score DESC
            LIMIT %s;
        """
        with psycopg.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (query, query, limit))
                rows = cur.fetchall()
        return [
            SearchHit(
                chunk_id=r[0],
                doc_id=r[1],
                source_code=r[2],
                title=r[3],
                content=r[4],
                lexical_score=float(r[5]),
            )
            for r in rows
        ]
