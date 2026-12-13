from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.routers.interviews import router as interviews_router
from app.routers.questions import router as questions_router
from app.routers.resumes import router as resumes_router


@asynccontextmanager
async def _lifespan(application: FastAPI) -> AsyncIterator[None]:
    try:
        yield
    finally:
        engine = getattr(application.state, "db_engine", None)
        if engine is not None:
            engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()

    application = FastAPI(
        title=resolved_settings.app_name,
        version="0.1.0",
        lifespan=_lifespan,
    )
    application.state.database_url = resolved_settings.database_url
    application.state.ollama_base_url = resolved_settings.ollama_base_url
    application.state.ollama_model = resolved_settings.ollama_model
    application.state.ollama_timeout_seconds = resolved_settings.ollama_timeout_seconds

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @application.get("/api/health", tags=["health"])
    def health_check() -> dict[str, str]:
        """Return service health status without external dependencies."""
        return {"status": "ok"}

    application.include_router(resumes_router)
    application.include_router(questions_router)
    application.include_router(interviews_router)

    return application


app = create_app()
