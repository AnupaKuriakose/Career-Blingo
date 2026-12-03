"""Healthcheck endpoint used to verify the API and database are reachable."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def healthcheck(db: Session = Depends(get_db)) -> dict:
    """Run a lightweight `SELECT 1` query and report the active database dialect."""
    settings = get_settings()
    db.execute(text("SELECT 1"))
    dialect = db.bind.dialect.name if db.bind is not None else "unknown"
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "database_dialect": dialect,
    }

