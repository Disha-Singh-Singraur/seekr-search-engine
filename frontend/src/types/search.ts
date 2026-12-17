export type RankingAlgorithm = "bm25" | "tfidf";

export interface HighlightSpan {
  start: number;
  end: number;
}

export interface SearchHit {
  doc_id: string;
  title: string;
  score: number;
  snippet: string;
  highlights: HighlightSpan[];
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface SearchResponse {
  query: string;
  algorithm: RankingAlgorithm;
  total_hits: number;
  page: number;
  page_size: number;
  took_ms: number;
  cache_hit: boolean;
  hits: SearchHit[];
}

export interface DocumentRecord {
  doc_id: string;
  title: string;
  content: string;
  metadata: Record<string, unknown>;
  doc_length: number;
  created_at: string;
  updated_at: string;
}

export interface BulkIngestResponse {
  ingested: number;
  duplicates: number;
  failed: number;
}

export interface IndexStats {
  total_docs: number;
  vocabulary_size: number;
  total_tokens: number;
  avg_doc_length: number;
  tombstone_count: number;
  tombstone_ratio: number;
  cache_hit_rate: number;
  cache_hits: number;
  cache_misses: number;
  index_version: number;
}

export interface AnalyticsData {
  total_searches: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  algorithm_counts: Record<string, number>;
  top_queries: { query: string; count: number; avg_latency_ms: number }[];
  recent_searches: {
    query: string;
    algorithm: string;
    result_count: number;
    latency_ms: number;
    cache_hit: boolean;
    created_at: string;
  }[];
}
