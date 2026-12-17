from typing import Any, Literal

from pydantic import BaseModel, Field


class HighlightSpan(BaseModel):
    start: int
    end: int


class SearchHitResponse(BaseModel):
    doc_id: str
    title: str
    score: float
    snippet: str
    highlights: list[HighlightSpan]
    metadata: dict[str, Any]
    created_at: str


class SearchResponse(BaseModel):
    query: str
    algorithm: Literal["bm25", "tfidf"]
    total_hits: int
    page: int
    page_size: int
    took_ms: float
    cache_hit: bool
    hits: list[SearchHitResponse]


class SuggestResponse(BaseModel):
    prefix: str
    suggestions: list[str]
