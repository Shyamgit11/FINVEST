from fastapi import APIRouter
from sqlalchemy import text

from app.ai.embeddings import get_embedder
from app.ai.engines import get_engine
from app.api.deps import DB
from app.core.config import get_settings
from app.services import market

router = APIRouter(tags=["System"])


@router.get("/health")
def health(db: DB) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/status")
def status(db: DB) -> dict:
    """Which integrations are active. Reports names only, never keys."""
    settings = get_settings()
    engine = get_engine()
    return {
        "version": "1.0.0",
        "data": market.data_meta(),
        "ai": {"name": engine.name, "mode": engine.mode},
        "embeddings": {
            "name": get_embedder().name,
            "mode": "live" if settings.embedding_provider == "openai" else "local",
        },
        "database": db.get_bind().dialect.name,
        "cache": "redis" if settings.redis_url else "in-process",
        "guest_access": settings.demo_login_enabled,
        "max_upload_mb": settings.max_upload_mb,
    }
