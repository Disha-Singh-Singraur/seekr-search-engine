import { useEffect, useRef, useState } from "react";
import { HelpCircle, Search } from "lucide-react";
import { api } from "../api/client";
import type { RankingAlgorithm } from "../types/search";

interface SearchBarProps {
  query: string;
  algorithm: RankingAlgorithm;
  onQueryChange: (q: string) => void;
  onAlgorithmChange: (algo: RankingAlgorithm) => void;
  onSubmit: (q: string) => void;
}

export function SearchBar({
  query,
  algorithm,
  onQueryChange,
  onAlgorithmChange,
  onSubmit,
}: SearchBarProps) {
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const [showSyntax, setShowSyntax] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "/" && document.activeElement !== inputRef.current) {
        const tag = (document.activeElement as HTMLElement)?.tagName;
        if (tag !== "INPUT" && tag !== "TEXTAREA") {
          e.preventDefault();
          inputRef.current?.focus();
        }
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  useEffect(() => {
    const lastToken = query.trim().split(/\s+/).pop() || "";
    if (lastToken.length < 2 || lastToken.startsWith('"')) {
      setSuggestions([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await api.suggest(lastToken, 6);
        setSuggestions(res.suggestions);
        setActiveIndex(-1);
      } catch {
        setSuggestions([]);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [query]);

  const applySuggestion = (s: string) => {
    const parts = query.trimEnd().split(/\s+/);
    parts[parts.length - 1] = s;
    const next = parts.join(" ");
    onQueryChange(next);
    setShowSuggestions(false);
    onSubmit(next);
  };

  return (
    <div className="relative">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          setShowSuggestions(false);
          if (query.trim()) onSubmit(query.trim());
        }}
        className="flex flex-col gap-2 sm:flex-row sm:items-center"
      >
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => {
              onQueryChange(e.target.value);
              setShowSuggestions(true);
            }}
            onFocus={() => setShowSuggestions(true)}
            onBlur={() => setTimeout(() => setShowSuggestions(false), 150)}
            onKeyDown={(e) => {
              if (!showSuggestions || suggestions.length === 0) return;
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setActiveIndex((prev) => (prev + 1) % suggestions.length);
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setActiveIndex((prev) => (prev <= 0 ? suggestions.length - 1 : prev - 1));
              } else if (e.key === "Enter" && activeIndex >= 0) {
                e.preventDefault();
                applySuggestion(suggestions[activeIndex]);
              }
            }}
            placeholder='Search documents... (press "/" to focus)'
            className="w-full rounded-md border border-zinc-300 bg-white py-2 pl-9 pr-16 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-zinc-900 focus:outline-none"
          />
          <button
            type="button"
            onClick={() => setShowSyntax((v) => !v)}
            title="Query syntax help"
            className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
          >
            <HelpCircle className="h-4 w-4" />
          </button>

          {showSuggestions && suggestions.length > 0 && (
            <ul className="absolute z-20 mt-1 w-full rounded-md border border-zinc-200 bg-white py-1 shadow-sm">
              {suggestions.map((s, idx) => (
                <li key={s}>
                  <button
                    type="button"
                    onMouseDown={() => applySuggestion(s)}
                    className={`flex w-full items-center px-3 py-1.5 text-left font-mono text-xs ${
                      idx === activeIndex
                        ? "bg-zinc-100 text-zinc-900"
                        : "text-zinc-700 hover:bg-zinc-50"
                    }`}
                  >
                    {s}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-md border border-zinc-300 bg-white p-0.5">
            {(["bm25", "tfidf"] as const).map((algo) => (
              <button
                key={algo}
                type="button"
                onClick={() => onAlgorithmChange(algo)}
                className={`rounded px-2.5 py-1 font-mono text-xs font-medium uppercase transition-colors ${
                  algorithm === algo
                    ? "bg-zinc-900 text-white"
                    : "text-zinc-600 hover:text-zinc-900"
                }`}
              >
                {algo}
              </button>
            ))}
          </div>

          <button
            type="submit"
            className="rounded-md bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800"
          >
            Search
          </button>
        </div>
      </form>

      {showSyntax && (
        <div className="mt-2 rounded-md border border-zinc-200 bg-white p-3 text-xs text-zinc-600">
          <div className="grid gap-1.5 sm:grid-cols-2">
            <div>
              <code className="rounded bg-zinc-100 px-1 py-0.5 font-mono text-zinc-900">
                "state of the art"
              </code>{" "}
              Exact phrase match
            </div>
            <div>
              <code className="rounded bg-zinc-100 px-1 py-0.5 font-mono text-zinc-900">
                python AND index
              </code>{" "}
              Boolean AND / OR / NOT
            </div>
            <div>
              <code className="rounded bg-zinc-100 px-1 py-0.5 font-mono text-zinc-900">
                search -java
              </code>{" "}
              Exclude term
            </div>
            <div>
              <code className="rounded bg-zinc-100 px-1 py-0.5 font-mono text-zinc-900">
                (bm25 OR tfidf) AND ranking
              </code>{" "}
              Grouped clauses
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
