from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.ingestion import DocumentChunk, PolicyDocument, chunk_document

router = APIRouter(prefix="/v1/documents", tags=["documents"])


class IngestRequest(BaseModel):
    document: PolicyDocument
    max_chars: int = Field(default=800, ge=100, le=4000)
    overlap: int = Field(default=120, ge=0, le=1000)


class IngestResponse(BaseModel):
    doc_id: str
    chunk_count: int
    redactions: dict[str, int]
    chunks: list[DocumentChunk]


@router.post("/ingest", response_model=IngestResponse)
def ingest_document(payload: IngestRequest, request: Request) -> IngestResponse:
    try:
        chunks, redactions = chunk_document(
            payload.document,
            max_chars=payload.max_chars,
            overlap=payload.overlap,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    request.app.state.search_service.index_chunks(chunks)

    return IngestResponse(
        doc_id=payload.document.doc_id,
        chunk_count=len(chunks),
        redactions=redactions,
        chunks=chunks,
    )
