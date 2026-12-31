from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.documents import router as documents_router
from app.api.health import router as health_router
from app.api.query import router as query_router
from app.api.search import router as search_router
from app.core.cache import CacheBackend, InMemoryCacheBackend, QueryCache, RateLimiter
from app.core.config import Settings, get_settings
from app.generation import AnswerGenerator, DeterministicPolicyAnswerer
from app.retrieval import HybridSearchService


def create_app(
    settings: Settings | None = None,
    search_service: HybridSearchService | None = None,
    cache_backend: CacheBackend | None = None,
    answerer: AnswerGenerator | None = None,
    rate_limit_max_requests: int = 30,
) -> FastAPI:
    resolved_settings = settings or get_settings()
    backend = cache_backend or InMemoryCacheBackend()

    application = FastAPI(
        title=resolved_settings.app_name,
        version="0.1.0",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.state.settings = resolved_settings
    application.state.search_service = search_service or HybridSearchService()
    application.state.query_cache = QueryCache(backend)
    application.state.rate_limiter = RateLimiter(backend, max_requests=rate_limit_max_requests)
    application.state.answerer = answerer or DeterministicPolicyAnswerer()

    application.include_router(health_router)
    application.include_router(documents_router)
    application.include_router(search_router)
    application.include_router(query_router)
    return application


app = create_app()
