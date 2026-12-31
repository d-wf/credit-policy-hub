from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.retrieval import SearchHit, TokenOverlapReranker, reciprocal_rank_fusion


def test_rrf_and_reranker_prioritize_exact_regulatory_code() -> None:
    vec_hits = [
        SearchHit(
            chunk_id="c1",
            doc_id="d1",
            source_code="POL-GEN",
            title="General Credit Guidelines",
            content="General rules for corporate loan provisioning.",
            vector_score=0.91,
        ),
        SearchHit(
            chunk_id="c2",
            doc_id="d2",
            source_code="CMN-4966",
            title="CMN 4.966 Stage 3 Provisioning",
            content="Stage 3 expected loss cure period after 90 days past due.",
            vector_score=0.84,
        ),
    ]
    lex_hits = [
        SearchHit(
            chunk_id="c2",
            doc_id="d2",
            source_code="CMN-4966",
            title="CMN 4.966 Stage 3 Provisioning",
            content="Stage 3 expected loss cure period after 90 days past due.",
            lexical_score=0.95,
        )
    ]

    fused = reciprocal_rank_fusion(vec_hits, lex_hits)
    reranked = TokenOverlapReranker().rerank("CMN-4966 Stage 3 cure period", fused)

    assert reranked[0].chunk_id == "c2"
    assert reranked[0].rerank_score > reranked[1].rerank_score


def test_ingest_then_hybrid_search_returns_redacted_hit() -> None:
    app = create_app(Settings(app_env="test"))
    client = TestClient(app)

    client.post(
        "/v1/documents/ingest",
        json={
            "document": {
                "doc_id": "scr-3040-manual",
                "title": "SCR Doc 3040 Reporting",
                "source_code": "SCR-3040",
                "content": (
                    "SCR 3040 requires monthly submission for borrower 12.ABC.345/01DE-99 "
                    "when exposure exceeds BRL 200."
                ),
            }
        },
    )
    client.post(
        "/v1/documents/ingest",
        json={
            "document": {
                "doc_id": "pix-faq",
                "title": "Pix Settlement FAQ",
                "source_code": "PIX-01",
                "content": "Pix instant settlement runs 24/7 across DICT keys.",
            }
        },
    )

    response = client.post(
        "/v1/search",
        json={"query": "SCR-3040 monthly submission exposure", "top_k": 2},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["hits"][0]["doc_id"] == "scr-3040-manual"
    assert "12.ABC.345/01DE-99" not in body["hits"][0]["content"]
    assert "[REDACTED_CNPJ]" in body["hits"][0]["content"]
