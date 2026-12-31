import json
from collections.abc import Iterator

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.generation import QueryAnswer
from app.privacy import redact_pii

router = APIRouter(prefix="/v1/query", tags=["query"])


class QueryRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)


def _format_sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _stream_answer(result: QueryAnswer) -> Iterator[str]:
    words = result.answer.split(" ")
    for i, word in enumerate(words):
        token = word if i == 0 else f" {word}"
        yield _format_sse("token", {"token": token})
    yield _format_sse(
        "citations",
        {"citations": [c.model_dump() for c in result.citations]},
    )
    yield _format_sse("done", {"cached": result.cached, "query": result.query})


@router.post("")
def query_policies(payload: QueryRequest, request: Request) -> StreamingResponse:
    client_id = request.headers.get("x-client-id") or (
        request.client.host if request.client else "anonymous"
    )
    if not request.app.state.rate_limiter.allow(client_id):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

    sanitized_query = redact_pii(payload.query).text
    cached_json = request.app.state.query_cache.get(sanitized_query, payload.top_k)
    if cached_json is not None:
        cached_answer = QueryAnswer.model_validate_json(cached_json)
        cached_answer.cached = True
        return StreamingResponse(
            _stream_answer(cached_answer),
            media_type="text/event-stream",
        )

    hits = request.app.state.search_service.search(sanitized_query, top_k=payload.top_k)
    answer = request.app.state.answerer.generate(sanitized_query, hits)
    request.app.state.query_cache.set(
        sanitized_query,
        payload.top_k,
        answer.model_dump_json(),
    )
    return StreamingResponse(
        _stream_answer(answer),
        media_type="text/event-stream",
    )
