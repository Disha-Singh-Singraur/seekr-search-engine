import { Clock, Filter, X } from "lucide-react";

interface FilterPanelProps {
  dateFrom: string;
  dateTo: string;
  metaKey: string;
  metaValue: string;
  history: string[];
  onDateFromChange: (v: string) => void;
  onDateToChange: (v: string) => void;
  onMetaKeyChange: (v: string) => void;
  onMetaValueChange: (v: string) => void;
  onClearFilters: () => void;
  onSelectHistory: (q: string) => void;
}

export function FilterPanel({
  dateFrom,
  dateTo,
  metaKey,
  metaValue,
  history,
  onDateFromChange,
  onDateToChange,
  onMetaKeyChange,
  onMetaValueChange,
  onClearFilters,
  onSelectHistory,
}: FilterPanelProps) {
  const hasFilters = Boolean(dateFrom || dateTo || metaKey || metaValue);

  return (
    <aside className="space-y-5">
      <div className="rounded-md border border-zinc-200 bg-white p-4">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-zinc-500">
            <Filter className="h-3.5 w-3.5" />
            Filters
          </h2>
          {hasFilters && (
            <button
              type="button"
              onClick={onClearFilters}
              className="flex items-center gap-0.5 text-xs text-zinc-500 hover:text-zinc-900"
            >
              <X className="h-3 w-3" />
              Clear
            </button>
          )}
        </div>

        <div className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block font-medium text-zinc-700">Created After</label>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => onDateFromChange(e.target.value)}
              className="w-full rounded border border-zinc-300 px-2 py-1.5 text-xs text-zinc-800 focus:border-zinc-900 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block font-medium text-zinc-700">Created Before</label>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => onDateToChange(e.target.value)}
              className="w-full rounded border border-zinc-300 px-2 py-1.5 text-xs text-zinc-800 focus:border-zinc-900 focus:outline-none"
            />
          </div>
          <div className="border-t border-zinc-100 pt-3">
            <label className="mb-1 block font-medium text-zinc-700">Metadata Match</label>
            <div className="grid grid-cols-2 gap-1.5">
              <input
                type="text"
                placeholder="key"
                value={metaKey}
                onChange={(e) => onMetaKeyChange(e.target.value)}
                className="rounded border border-zinc-300 px-2 py-1.5 font-mono text-xs focus:border-zinc-900 focus:outline-none"
              />
              <input
                type="text"
                placeholder="value"
                value={metaValue}
                onChange={(e) => onMetaValueChange(e.target.value)}
                className="rounded border border-zinc-300 px-2 py-1.5 font-mono text-xs focus:border-zinc-900 focus:outline-none"
              />
            </div>
          </div>
        </div>
      </div>

      <div className="rounded-md border border-zinc-200 bg-white p-4">
        <h2 className="mb-2.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-zinc-500">
          <Clock className="h-3.5 w-3.5" />
          Search History
        </h2>
        {history.length === 0 ? (
          <p className="text-xs text-zinc-400">No recent queries in this session.</p>
        ) : (
          <ul className="space-y-1">
            {history.map((item, idx) => (
              <li key={`${item}-${idx}`}>
                <button
                  type="button"
                  onClick={() => onSelectHistory(item)}
                  className="w-full truncate rounded px-2 py-1 text-left font-mono text-xs text-zinc-700 hover:bg-zinc-100 hover:text-zinc-900"
                >
                  {item}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </aside>
  );
}
