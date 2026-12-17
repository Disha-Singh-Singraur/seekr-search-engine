import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import get_engine
from app.core.engine import SearchEngine
from app.core.query_parser import QuerySyntaxError
from app.models.search import (
    HighlightSpan,
    SearchHitResponse,
    SearchResponse,
    SuggestResponse,
)

router = APIRouter(tags=["search"])


@router.get("/search", response_model=SearchResponse)
def search_documents(
    q: str = Query(..., min_length=1, description="Search query string"),
    algorithm: Literal["bm25", "tfidf"] = Query("bm25"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    metadata: str | None = Query(None, description="JSON-encoded metadata key-value filter"),
    engine: SearchEngine = Depends(get_engine),
) -> SearchResponse:
    metadata_filter: dict[str, str] | None = None
    if metadata:
        try:
            parsed = json.loads(metadata)
            if not isinstance(parsed, dict):
                raise ValueError("metadata must be a JSON object")
            metadata_filter = {str(k): str(v) for k, v in parsed.items()}
        except (json.JSONDecodeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid metadata filter: {exc}",
            ) from exc

    try:
        res = engine.search(
            query=q,
            algorithm=algorithm,
            page=page,
            page_size=page_size,
            date_from=date_from,
            date_to=date_to,
            metadata_filter=metadata_filter,
        )
    except QuerySyntaxError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid query syntax: {exc}",
        ) from exc

    return SearchResponse(
        query=res.query,
        algorithm=algorithm,
        total_hits=res.total_hits,
        page=res.page,
        page_size=res.page_size,
        took_ms=res.took_ms,
        cache_hit=res.cache_hit,
        hits=[
            SearchHitResponse(
                doc_id=h.doc_id,
                title=h.title,
                score=h.score,
                snippet=h.snippet,
                highlights=[HighlightSpan(start=s, end=e) for s, e in h.highlights],
                metadata=h.metadata,
                created_at=h.created_at,
            )
            for h in res.hits
        ],
    )


@router.get("/suggest", response_model=SuggestResponse)
def suggest_queries(
    prefix: str = Query(..., min_length=1),
    limit: int = Query(8, ge=1, le=20),
    engine: SearchEngine = Depends(get_engine),
) -> SuggestResponse:
    suggestions = engine.suggest(prefix=prefix, limit=limit)
    return SuggestResponse(prefix=prefix, suggestions=suggestions)
