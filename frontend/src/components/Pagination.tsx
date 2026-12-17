import { ChevronLeft, ChevronRight } from "lucide-react";

interface PaginationProps {
  page: number;
  pageSize: number;
  totalHits: number;
  onPageChange: (next: number) => void;
}

export function Pagination({
  page,
  pageSize,
  totalHits,
  onPageChange,
}: PaginationProps) {
  const totalPages = Math.max(1, Math.ceil(totalHits / pageSize));
  if (totalHits === 0 || totalPages <= 1) return null;

  return (
    <div className="mt-5 flex items-center justify-between border-t border-zinc-200 pt-4 text-xs text-zinc-600">
      <div className="font-mono">
        Page {page} of {totalPages}
      </div>
      <div className="flex items-center gap-1.5">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          className="inline-flex items-center gap-1 rounded border border-zinc-300 bg-white px-2.5 py-1.5 font-medium text-zinc-700 hover:bg-zinc-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <ChevronLeft className="h-3.5 w-3.5" />
          Prev
        </button>
        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          className="inline-flex items-center gap-1 rounded border border-zinc-300 bg-white px-2.5 py-1.5 font-medium text-zinc-700 hover:bg-zinc-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Next
          <ChevronRight className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}
