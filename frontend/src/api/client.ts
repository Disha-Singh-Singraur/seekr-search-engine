import type {
  AnalyticsData,
  BulkIngestResponse,
  DocumentRecord,
  IndexStats,
  RankingAlgorithm,
  SearchResponse,
} from "../types/search";

const API_BASE = "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) {
        message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore non-JSON error bodies
    }
    throw new Error(message);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export interface SearchParams {
  q: string;
  algorithm: RankingAlgorithm;
  page: number;
  pageSize: number;
  dateFrom?: string;
  dateTo?: string;
  metadata?: Record<string, string>;
}

export const api = {
  search(params: SearchParams): Promise<SearchResponse> {
    const qs = new URLSearchParams({
      q: params.q,
      algorithm: params.algorithm,
      page: String(params.page),
      page_size: String(params.pageSize),
    });
    if (params.dateFrom) qs.set("date_from", params.dateFrom);
    if (params.dateTo) qs.set("date_to", params.dateTo);
    if (params.metadata && Object.keys(params.metadata).length > 0) {
      qs.set("metadata", JSON.stringify(params.metadata));
    }
    return request<SearchResponse>(`/search?${qs.toString()}`);
  },

  suggest(prefix: string, limit = 8): Promise<{ prefix: string; suggestions: string[] }> {
    const qs = new URLSearchParams({ prefix, limit: String(limit) });
    return request(`/suggest?${qs.toString()}`);
  },

  getDocument(docId: string): Promise<DocumentRecord> {
    return request(`/documents/${encodeURIComponent(docId)}`);
  },

  ingestDocument(payload: {
    title: string;
    content: string;
    metadata: Record<string, unknown>;
  }): Promise<DocumentRecord> {
    return request("/documents", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  uploadBulkFile(file: File): Promise<BulkIngestResponse> {
    const form = new FormData();
    form.append("file", file);
    return request("/documents/bulk/upload", {
      method: "POST",
      body: form,
    });
  },

  deleteDocument(docId: string): Promise<void> {
    return request(`/documents/${encodeURIComponent(docId)}`, { method: "DELETE" });
  },

  getStats(): Promise<IndexStats> {
    return request("/stats");
  },

  getAnalytics(limit = 20): Promise<AnalyticsData> {
    return request(`/analytics?limit=${limit}`);
  },
};
