import { useCallback, useEffect, useState } from "react";
import { BarChart3, Database, FilePlus2, Search } from "lucide-react";
import { api } from "./api/client";
import { DocumentModal } from "./components/DocumentModal";
import { FilterPanel } from "./components/FilterPanel";
import { IngestView } from "./components/IngestModal";
import { Pagination } from "./components/Pagination";
import { ResultList } from "./components/ResultList";
import { SearchBar } from "./components/SearchBar";
import { StatsDashboard } from "./components/StatsDashboard";
import type { RankingAlgorithm, SearchResponse } from "./types/search";

type Tab = "search" | "ingest" | "stats";

export default function App() {
  const [tab, setTab] = useState<Tab>("search");
  const [query, setQuery] = useState("");
  const [algorithm, setAlgorithm] = useState<RankingAlgorithm>("bm25");
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [metaKey, setMetaKey] = useState("");
  const [metaValue, setMetaValue] = useState("");

  const [result, setResult] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [history, setHistory] = useState<string[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [indexedDocs, setIndexedDocs] = useState<number | null>(null);

  const refreshDocCount = useCallback(async () => {
    try {
      const stats = await api.getStats();
      setIndexedDocs(stats.total_docs);
    } catch {
      // ignore if backend not ready
    }
  }, []);

  useEffect(() => {
    refreshDocCount();
  }, [refreshDocCount]);

  const executeSearch = useCallback(
    async (q: string, targetPage = 1, targetAlgo = algorithm) => {
      const trimmed = q.trim();
      if (!trimmed) return;

      setLoading(true);
      setError(null);
      try {
        const metadata =
          metaKey.trim() && metaValue.trim()
            ? { [metaKey.trim()]: metaValue.trim() }
            : undefined;
        const res = await api.search({
          q: trimmed,
          algorithm: targetAlgo,
          page: targetPage,
          pageSize,
          dateFrom: dateFrom || undefined,
          dateTo: dateTo ? `${dateTo}T23:59:59` : undefined,
          metadata,
        });
        setResult(res);
        setPage(targetPage);
        setHistory((prev) => [trimmed, ...prev.filter((item) => item !== trimmed)].slice(0, 10));
      } catch (err) {
        setError(err instanceof Error ? err.message : "Search failed");
      } finally {
        setLoading(false);
      }
    },
    [algorithm, dateFrom, dateTo, metaKey, metaValue]
  );

  return (
    <div className="min-h-screen bg-zinc-50 text-zinc-900">
      <header className="border-b border-zinc-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-6">
            <div className="flex items-center gap-2">
              <span className="font-mono text-base font-bold tracking-tight text-zinc-900">
                seekr
              </span>
              {indexedDocs !== null && (
                <span className="inline-flex items-center gap-1 rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 font-mono text-[11px] text-zinc-600">
                  <Database className="h-3 w-3" />
                  {indexedDocs.toLocaleString()} docs
                </span>
              )}
            </div>

            <nav className="flex items-center gap-1">
              {[
                { id: "search" as const, label: "Search", icon: Search },
                { id: "ingest" as const, label: "Ingest", icon: FilePlus2 },
                { id: "stats" as const, label: "Index & Analytics", icon: BarChart3 },
              ].map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setTab(item.id)}
                    className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                      tab === item.id
                        ? "bg-zinc-900 text-white"
                        : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {item.label}
                  </button>
                );
              })}
            </nav>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        {tab === "search" && (
          <div className="space-y-5">
            <SearchBar
              query={query}
              algorithm={algorithm}
              onQueryChange={setQuery}
              onAlgorithmChange={(nextAlgo) => {
                setAlgorithm(nextAlgo);
                if (query.trim()) executeSearch(query, 1, nextAlgo);
              }}
              onSubmit={(q) => executeSearch(q, 1, algorithm)}
            />

            <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
              <FilterPanel
                dateFrom={dateFrom}
                dateTo={dateTo}
                metaKey={metaKey}
                metaValue={metaValue}
                history={history}
                onDateFromChange={setDateFrom}
                onDateToChange={setDateTo}
                onMetaKeyChange={setMetaKey}
                onMetaValueChange={setMetaValue}
                onClearFilters={() => {
                  setDateFrom("");
                  setDateTo("");
                  setMetaKey("");
                  setMetaValue("");
                }}
                onSelectHistory={(q) => {
                  setQuery(q);
                  executeSearch(q, 1, algorithm);
                }}
              />

              <div>
                <ResultList
                  result={result}
                  loading={loading}
                  error={error}
                  onSelectDocument={(docId) => setSelectedDocId(docId)}
                />
                {result && (
                  <Pagination
                    page={page}
                    pageSize={pageSize}
                    totalHits={result.total_hits}
                    onPageChange={(nextPage) => executeSearch(query, nextPage, algorithm)}
                  />
                )}
              </div>
            </div>
          </div>
        )}

        {tab === "ingest" && <IngestView onIngested={refreshDocCount} />}
        {tab === "stats" && <StatsDashboard />}
      </main>

      <DocumentModal
        docId={selectedDocId}
        onClose={() => setSelectedDocId(null)}
        onDeleted={() => {
          refreshDocCount();
          if (query.trim()) executeSearch(query, page, algorithm);
        }}
      />
    </div>
  );
}
