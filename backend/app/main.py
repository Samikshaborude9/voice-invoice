import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api import router
from app.core.api_key_auth import ApiKeyMiddleware
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.services.messages_master import MasterError

logger = logging.getLogger("voice_invoice")


def _upgrade_sqlite() -> None:
    """create_all never alters existing tables: add the columns introduced after a dev database was created."""
    from sqlalchemy import inspect, text

    wanted = {"invoices": "location_id", "stock_movements": "location_id"}
    insp = inspect(engine)
    with engine.begin() as conn:
        have = {c["name"] for c in insp.get_columns("firm_settings")}
        for column, ddl in (("address", "VARCHAR(300)"), ("phone", "VARCHAR(20)"), ("email", "VARCHAR(254)")):
            if column not in have:
                conn.execute(text(f"ALTER TABLE firm_settings ADD COLUMN {column} {ddl}"))
        for table, column in wanted.items():
            if column not in {c["name"] for c in insp.get_columns(table)}:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} INTEGER REFERENCES stock_locations (id)"))


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.is_sqlite:
        # Local zero-setup mode: build tables + load the sample catalog.
        # On Neon the schema is applied with `python scripts/init_db.py` instead.
        from app import models  # noqa: F401
        from app.core.seed_loader import load_seed

        Base.metadata.create_all(engine)
        _upgrade_sqlite()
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


@app.exception_handler(MasterError)
async def master_error_handler(_: Request, err: MasterError) -> JSONResponse:
    return JSONResponse(status_code=err.status, content={"detail": err.message("en"), "code": err.key})

