"""FastAPI application entrypoint.

This is the file Uvicorn loads (`uvicorn app.main:app`). It wires together:
1. Database initialization on startup (`lifespan`)
2. CORS middleware so the React frontend can talk to the API
3. Route groups (`/api/health`, `/api/outreach/*`, `/api/crm/*`)
"""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, crm, health, outreach, prep
from app.api.routes.auth import get_current_user
from app.core.config import get_settings
from app.core.database import Base, engine


# `@asynccontextmanager` lets FastAPI run code before the server starts (`yield`)
# and cleanup code when the server shuts down (after `yield`).
@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure local dev tables exist automatically; production uses `alembic upgrade head`.
    Base.metadata.create_all(bind=engine)
    yield


def create_app() -> FastAPI:
    """App factory pattern: makes it easy to spin up clean app instances in pytest."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )

    # CORS tells browsers which frontend URLs are permitted to make cross-origin API calls.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register each router under `/api` so routes become `/api/health`, `/api/outreach/...`, etc.
    app.include_router(health.router, prefix=settings.api_prefix)
    app.include_router(auth.router, prefix=settings.api_prefix)
    app.include_router(outreach.router, prefix=settings.api_prefix, dependencies=[Depends(get_current_user)])
    app.include_router(crm.router, prefix=settings.api_prefix, dependencies=[Depends(get_current_user)])
    app.include_router(prep.router, prefix=settings.api_prefix, dependencies=[Depends(get_current_user)])
    return app


# Module-level ASGI app object imported by Uvicorn.
app = create_app()
