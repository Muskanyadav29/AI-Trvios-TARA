"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from clean_app.presentation.api.dependencies import AppContainer, build_container
from clean_app.presentation.api.routes import chat, trips, bookings, places, ingest, train, itinerary, unified, flights, swarm

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize services and optionally index trips and platform knowledge on startup."""
    container: AppContainer = app.state.container
    if container.settings.auto_index_trips:
        container.index_trips.execute()
        container.index_knowledge.execute()
    yield


def create_app(container: AppContainer | None = None) -> FastAPI:
    """Build the FastAPI application."""
    resolved_container = container or build_container()

    app = FastAPI(
        title="Trip Chat & Training API",
        description="Unified 1-API for AI Chat, FAQ, PDF, Website, MongoDB Trips Training, and Itinerary Planning.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.container = resolved_container

    @app.get("/health")
    def health() -> dict[str, str | int]:
        return {
            "status": "ok",
            "indexed_trips": resolved_container.vector_store.count(),
            "indexed_knowledge": resolved_container.vector_store.count_knowledge(),
        }

    app.include_router(unified.router, prefix="/api")
    app.include_router(trips.router, prefix="/api")
    app.include_router(chat.router, prefix="/api")
    app.include_router(bookings.router, prefix="/api")
    app.include_router(places.router, prefix="/api")
    app.include_router(ingest.router, prefix="/api")
    app.include_router(train.router, prefix="/api")
    app.include_router(itinerary.router, prefix="/api")
    app.include_router(flights.router, prefix="/api")
    app.include_router(swarm.router, prefix="/api")

    @app.middleware("http")
    async def add_no_cache_headers(request, call_next):
        response = await call_next(request)
        path = request.url.path
        if path.endswith((".html", ".js", ".css")):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")

    return app


app = create_app()
