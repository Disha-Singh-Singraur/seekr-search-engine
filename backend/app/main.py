from contextlib import asynccontextmanager
import logging
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_analytics import router as analytics_router
from app.api.routes_documents import router as documents_router
from app.api.routes_search import router as search_router
from app.config import Settings, configure_logging, get_settings
from app.core.engine import SearchEngine
from app.db.database import Database
from app.db.repository import SQLiteRepository

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db = Database(cfg.db_path)
        repo = SQLiteRepository(db)
        engine = SearchEngine(
            repository=repo,
            enable_stopwords=cfg.enable_stopwords,
            enable_stemming=cfg.enable_stemming,
            bm25_k1=cfg.bm25_k1,
            bm25_b=cfg.bm25_b,
            cache_size=cfg.cache_size,
            compaction_ratio=cfg.tombstone_compaction_ratio,
        )
        hydrated = engine.hydrate_from_db()
        logger.info("Seekr started. Hydrated %d documents from %s", hydrated, cfg.db_path)
        app.state.engine = engine
        yield

    app = FastAPI(
        title="Seekr — Mini Search Engine",
        version="1.0.0",
        description="Production-inspired inverted index search engine with BM25 and TF-IDF ranking.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(documents_router, prefix=cfg.api_prefix)
    app.include_router(search_router, prefix=cfg.api_prefix)
    app.include_router(analytics_router, prefix=cfg.api_prefix)

    return app


app = create_app()
