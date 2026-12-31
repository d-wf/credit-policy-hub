from fastapi import FastAPI

from app.api.documents import router as documents_router
from app.api.health import router as health_router
from app.api.search import router as search_router
from app.core.config import Settings, get_settings
from app.retrieval import HybridSearchService


def create_app(
    settings: Settings | None = None,
    search_service: HybridSearchService | None = None,
) -> FastAPI:
    resolved_settings = settings or get_settings()
    application = FastAPI(
        title=resolved_settings.app_name,
        version="0.1.0",
    )
    application.state.settings = resolved_settings
    application.state.search_service = search_service or HybridSearchService()
    application.include_router(health_router)
    application.include_router(documents_router)
    application.include_router(search_router)
    return application


app = create_app()
