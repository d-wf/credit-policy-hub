from app.ingestion import DocumentChunk
from app.retrieval.embeddings import DeterministicEmbeddingProvider, EmbeddingProvider
from app.retrieval.reranker import (
    Reranker,
    SearchHit,
    TokenOverlapReranker,
    reciprocal_rank_fusion,
)
from app.retrieval.store import InMemoryPolicyStore, PolicyStore


class HybridSearchService:
    """Coordinates embedding, vector + lexical retrieval, RRF fusion, and reranking."""

    def __init__(
        self,
        store: PolicyStore | None = None,
        embedder: EmbeddingProvider | None = None,
        reranker: Reranker | None = None,
    ) -> None:
        self._store = store or InMemoryPolicyStore()
        self._embedder = embedder or DeterministicEmbeddingProvider()
        self._reranker = reranker or TokenOverlapReranker()

    def index_chunks(self, chunks: list[DocumentChunk]) -> None:
        if not chunks:
            return
        embeddings = [self._embedder.embed(chunk.content) for chunk in chunks]
        self._store.upsert_chunks(chunks, embeddings)

    def search(self, query: str, top_k: int = 5) -> list[SearchHit]:
        candidate_limit = max(top_k * 3, 10)
        query_vec = self._embedder.embed(query)
        vector_hits = self._store.vector_search(query_vec, limit=candidate_limit)
        lexical_hits = self._store.lexical_search(query, limit=candidate_limit)
        fused = reciprocal_rank_fusion(vector_hits, lexical_hits)
        reranked = self._reranker.rerank(query, fused)
        return reranked[:top_k]
