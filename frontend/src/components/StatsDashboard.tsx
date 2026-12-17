import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api } from "../api/client";
import type { AnalyticsData, IndexStats } from "../types/search";

export function StatsDashboard() {
  const [stats, setStats] = useState<IndexStats | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [s, a] = await Promise.all([api.getStats(), api.getAnalytics(20)]);
      setStats(s);
      setAnalytics(a);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load statistics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) {
    return <p className="text-sm text-zinc-500">Loading index metrics...</p>;
  }
  if (error) {
    return <p className="text-sm text-red-600">{error}</p>;
  }
  if (!stats || !analytics) return null;

  const metricCards = [
    { label: "Indexed Documents", value: stats.total_docs.toLocaleString() },
    { label: "Vocabulary Size", value: stats.vocabulary_size.toLocaleString() },
    { label: "Total Tokens", value: stats.total_tokens.toLocaleString() },
    { label: "Avg Doc Length", value: `${stats.avg_doc_length} tok` },
    { label: "Cache Hit Rate", value: `${(stats.cache_hit_rate * 100).toFixed(1)}%` },
    { label: "p50 / p95 Latency", value: `${analytics.p50_latency_ms} / ${analytics.p95_latency_ms} ms` },
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-zinc-900">Index &amp; Query Telemetry</h2>
        <button
          type="button"
          onClick={load}
          className="inline-flex items-center gap-1.5 rounded border border-zinc-300 bg-white px-2.5 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {metricCards.map((m) => (
          <div key={m.label} className="rounded-md border border-zinc-200 bg-white p-3.5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
              {m.label}
            </div>
            <div className="mt-1 font-mono text-base font-semibold text-zinc-900">
              {m.value}
            </div>
          </div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-md border border-zinc-200 bg-white p-4">
          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-zinc-500">
            Top Queries
          </h3>
          {analytics.top_queries.length === 0 ? (
            <p className="text-xs text-zinc-400">No search queries recorded yet.</p>
          ) : (
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-zinc-200 text-zinc-500">
                  <th className="pb-2 font-medium">Query</th>
                  <th className="pb-2 font-medium">Count</th>
                  <th className="pb-2 text-right font-medium">Avg ms</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 font-mono">
                {analytics.top_queries.map((q) => (
                  <tr key={q.query}>
                    <td className="py-1.5 text-zinc-900">{q.query}</td>
                    <td className="py-1.5 text-zinc-600">{q.count}</td>
                    <td className="py-1.5 text-right text-zinc-600">{q.avg_latency_ms}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <section className="rounded-md border border-zinc-200 bg-white p-4">
          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-zinc-500">
            Recent Searches
          </h3>
          {analytics.recent_searches.length === 0 ? (
            <p className="text-xs text-zinc-400">No search history recorded yet.</p>
          ) : (
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-zinc-200 text-zinc-500">
                  <th className="pb-2 font-medium">Query</th>
                  <th className="pb-2 font-medium">Algo</th>
                  <th className="pb-2 font-medium">Hits</th>
                  <th className="pb-2 text-right font-medium">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 font-mono">
                {analytics.recent_searches.map((r, idx) => (
                  <tr key={`${r.created_at}-${idx}`}>
                    <td className="max-w-[180px] truncate py-1.5 text-zinc-900">{r.query}</td>
                    <td className="py-1.5 uppercase text-zinc-600">{r.algorithm}</td>
                    <td className="py-1.5 text-zinc-600">{r.result_count}</td>
                    <td className="py-1.5 text-right text-zinc-600">{r.latency_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>
    </div>
  );
}
