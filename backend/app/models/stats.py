from pydantic import BaseModel


class IndexStatsResponse(BaseModel):
    total_docs: int
    vocabulary_size: int
    total_tokens: int
    avg_doc_length: float
    tombstone_count: int
    tombstone_ratio: float
    cache_hit_rate: float
    cache_hits: int
    cache_misses: int
    index_version: int


class TopQueryItem(BaseModel):
    query: str
    count: int
    avg_latency_ms: float


class RecentSearchItem(BaseModel):
    query: str
    algorithm: str
    result_count: int
    latency_ms: float
    cache_hit: bool
    created_at: str


class AnalyticsResponse(BaseModel):
    total_searches: int
    p50_latency_ms: float
    p95_latency_ms: float
    algorithm_counts: dict[str, int]
    top_queries: list[TopQueryItem]
    recent_searches: list[RecentSearchItem]


class HealthResponse(BaseModel):
    status: str
    db_connected: bool
    indexed_docs: int
