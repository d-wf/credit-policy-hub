from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.retrieval import SearchHit

router = APIRouter(prefix="/v1/search", tags=["search"])


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)


class SearchResponse(BaseModel):
    query: str
    total: int
    hits: list[SearchHit]


@router.post("", response_model=SearchResponse)
def search_policies(payload: SearchRequest, request: Request) -> SearchResponse:
    hits = request.app.state.search_service.search(payload.query, top_k=payload.top_k)
    return SearchResponse(query=payload.query, total=len(hits), hits=hits)
