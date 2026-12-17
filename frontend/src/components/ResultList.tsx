import type { HighlightSpan, SearchResponse } from "../types/search";

interface ResultListProps {
  result: SearchResponse | null;
  loading: boolean;
  error: string | null;
  onSelectDocument: (docId: string) => void;
}

function renderHighlightedSnippet(snippet: string, highlights: HighlightSpan[]) {
  if (!highlights || highlights.length === 0) {
    return <span>{snippet}</span>;
  }

  const sorted = [...highlights].sort((a, b) => a.start - b.start);
  const parts: JSX.Element[] = [];
  let cursor = 0;

  sorted.forEach((span, idx) => {
    const start = Math.max(cursor, span.start);
    const end = Math.min(snippet.length, span.end);
    if (start > cursor) {
      parts.push(<span key={`t-${idx}`}>{snippet.slice(cursor, start)}</span>);
    }
    if (end > start) {
      parts.push(
        <mark
          key={`h-${idx}`}
          className="rounded-sm bg-amber-100 px-0.5 font-medium text-zinc-900"
        >
          {snippet.slice(start, end)}
        </mark>
      );
      cursor = end;
    }
  });

  if (cursor < snippet.length) {
    parts.push(<span key="tail">{snippet.slice(cursor)}</span>);
  }
  return <>{parts}</>;
}

export function ResultList({
  result,
  loading,
  error,
  onSelectDocument,
}: ResultListProps) {
  if (error) {
    return (
      <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
        {error}
      </div>
    );
  }

  if (loading) {
    return (
      <div className="space-y-3">
        {[1, 2, 3].map((n) => (
          <div key={n} className="h-24 animate-pulse rounded-md border border-zinc-200 bg-white p-4" />
        ))}
      </div>
    );
  }

  if (!result) {
    return (
      <div className="rounded-md border border-zinc-200 bg-white p-8 text-center">
        <p className="text-sm text-zinc-600">
          Enter a query above to search the inverted index.
        </p>
        <p className="mt-1 font-mono text-xs text-zinc-400">
          Supports BM25 &amp; TF-IDF ranking, "exact phrases", AND / OR / NOT, and -exclusions.
        </p>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200 pb-2 text-xs text-zinc-500">
        <div>
          <span className="font-mono font-medium text-zinc-900">{result.total_hits}</span>{" "}
          {result.total_hits === 1 ? "result" : "results"}
        </div>
        <div className="flex items-center gap-3 font-mono">
          <span>{result.took_ms.toFixed(2)} ms</span>
          <span className="uppercase">{result.algorithm}</span>
          {result.cache_hit && (
            <span className="rounded bg-zinc-100 px-1.5 py-0.5 text-[11px] text-zinc-700">
              CACHE HIT
            </span>
          )}
        </div>
      </div>

      {result.hits.length === 0 ? (
        <div className="rounded-md border border-zinc-200 bg-white p-8 text-center text-sm text-zinc-500">
          No matching documents found for <span className="font-mono text-zinc-800">{result.query}</span>.
        </div>
      ) : (
        <div className="space-y-2.5">
          {result.hits.map((hit) => (
            <article
              key={hit.doc_id}
              className="rounded-md border border-zinc-200 bg-white p-4 transition-colors hover:border-zinc-300"
            >
              <div className="flex items-start justify-between gap-3">
                <button
                  type="button"
                  onClick={() => onSelectDocument(hit.doc_id)}
                  className="text-left text-base font-semibold text-zinc-900 hover:underline"
                >
                  {hit.title}
                </button>
                <span className="shrink-0 rounded bg-zinc-100 px-1.5 py-0.5 font-mono text-xs text-zinc-700">
                  {hit.score.toFixed(4)}
                </span>
              </div>

              <p className="mt-1.5 text-sm leading-relaxed text-zinc-600">
                {renderHighlightedSnippet(hit.snippet, hit.highlights)}
              </p>

              <div className="mt-2.5 flex flex-wrap items-center gap-2 font-mono text-[11px] text-zinc-400">
                <span>id:{hit.doc_id.slice(0, 8)}</span>
                <span>•</span>
                <span>{hit.created_at.slice(0, 10)}</span>
                {Object.entries(hit.metadata).map(([k, v]) => (
                  <span
                    key={k}
                    className="rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 text-zinc-600"
                  >
                    {k}={String(v)}
                  </span>
                ))}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
