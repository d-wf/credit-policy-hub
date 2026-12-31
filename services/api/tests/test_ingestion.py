from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_ingest_endpoint_chunks_and_redacts_pii() -> None:
    app = create_app(Settings(app_env="test"))
    client = TestClient(app)

    content = (
        "CMN 4.966 Stage 3 rule applies to borrower 12.ABC.345/01DE-99. "
        + ("Credit policy clause detailing collateral haircut and covenant cure period. " * 6)
    )
    response = client.post(
        "/v1/documents/ingest",
        json={
            "document": {
                "doc_id": "cmn-4966-s3",
                "title": "CMN 4.966 Stage Rules",
                "source_code": "CMN-4966",
                "version": "2026.1",
                "content": content,
            },
            "max_chars": 200,
            "overlap": 40,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["doc_id"] == "cmn-4966-s3"
    assert body["chunk_count"] >= 2
    assert body["redactions"] == {"REDACTED_CNPJ": 1}
    assert all("12.ABC.345/01DE-99" not in c["content"] for c in body["chunks"])
    assert body["chunks"][0]["metadata"]["source_code"] == "CMN-4966"
