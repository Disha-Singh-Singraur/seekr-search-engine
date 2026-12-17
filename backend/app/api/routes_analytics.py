from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_engine
from app.core.engine import SearchEngine
from app.models.stats import (
    AnalyticsResponse,
    HealthResponse,
    IndexStatsResponse,
)

router = APIRouter(tags=["analytics"])


@router.get("/stats", response_model=IndexStatsResponse)
def get_index_stats(engine: SearchEngine = Depends(get_engine)) -> IndexStatsResponse:
    return IndexStatsResponse(**engine.get_stats())


@router.get("/analytics", response_model=AnalyticsResponse)
def get_search_analytics(
    limit: int = Query(20, ge=1, le=100),
    engine: SearchEngine = Depends(get_engine),
) -> AnalyticsResponse:
    return AnalyticsResponse(**engine.repo.get_analytics(limit=limit))


@router.get("/health", response_model=HealthResponse)
def health_check(engine: SearchEngine = Depends(get_engine)) -> HealthResponse:
    db_ok = engine.repo.ping()
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        db_connected=db_ok,
        indexed_docs=engine.index.total_docs,
    )
