import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import router
from app.core.api_key_auth import ApiKeyMiddleware
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine

logger = logging.getLogger("voice_invoice")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.is_sqlite:
        # Local zero-setup mode: build tables + load the sample catalog.
        # On Neon the schema is applied with `python scripts/init_db.py` instead.
        from app import models  # noqa: F401
        from app.core.seed_loader import load_seed

        Base.metadata.create_all(engine)
        with SessionLocal() as db:
            load_seed(db)
        logger.warning("Using local SQLite (%s). Set DATABASE_URL to your Neon string for real use.", settings.database_url)
    if not settings.api_key:
        logger.warning("API_KEY is empty - the API is open. Set API_KEY in .env before deploying.")
    if not settings.azure_openai_configured:
        logger.info("Azure OpenAI not configured: using rule-based parsing only.")
    yield


app = FastAPI(title="Voice Invoice API", version="1.0.0", lifespan=lifespan)

# Outermost first on the way in: CORS (preflight) -> API key -> routes.
app.add_middleware(ApiKeyMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
