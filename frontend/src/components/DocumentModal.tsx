import { useEffect, useState } from "react";
import { Trash2, X } from "lucide-react";
import { api } from "../api/client";
import type { DocumentRecord } from "../types/search";

interface DocumentModalProps {
  docId: string | null;
  onClose: () => void;
  onDeleted: (docId: string) => void;
}

export function DocumentModal({ docId, onClose, onDeleted }: DocumentModalProps) {
  const [doc, setDoc] = useState<DocumentRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (!docId) {
      setDoc(null);
      return;
    }
    setLoading(true);
    setError(null);
    api
      .getDocument(docId)
      .then(setDoc)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load document"))
      .finally(() => setLoading(false));
  }, [docId]);

  if (!docId) return null;

  const handleDelete = async () => {
    if (!docId) return;
    setDeleting(true);
    try {
      await api.deleteDocument(docId);
      onDeleted(docId);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/40 p-4">
      <div className="flex max-h-[85vh] w-full max-w-2xl flex-col rounded-md border border-zinc-200 bg-white shadow-lg">
        <div className="flex items-center justify-between border-b border-zinc-200 px-5 py-3.5">
          <span className="font-mono text-xs text-zinc-500">doc:{docId}</span>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          {loading && <p className="text-sm text-zinc-500">Loading document...</p>}
          {error && <p className="text-sm text-red-600">{error}</p>}
          {doc && (
            <div className="space-y-4">
              <h2 className="text-lg font-semibold text-zinc-900">{doc.title}</h2>
              <div className="flex flex-wrap gap-3 font-mono text-xs text-zinc-500">
                <span>tokens: {doc.doc_length}</span>
                <span>created: {doc.created_at.slice(0, 19).replace("T", " ")}Z</span>
              </div>
              <div className="whitespace-pre-wrap rounded border border-zinc-200 bg-zinc-50 p-4 text-sm leading-relaxed text-zinc-800">
                {doc.content}
              </div>
              {Object.keys(doc.metadata).length > 0 && (
                <div>
                  <h3 className="mb-1 text-xs font-semibold uppercase tracking-wider text-zinc-500">
                    Metadata
                  </h3>
                  <pre className="overflow-x-auto rounded border border-zinc-200 bg-zinc-50 p-3 font-mono text-xs text-zinc-700">
                    {JSON.stringify(doc.metadata, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2 border-t border-zinc-200 px-5 py-3">
          <button
            type="button"
            onClick={handleDelete}
            disabled={deleting || !doc}
            className="inline-flex items-center gap-1.5 rounded border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-medium text-red-700 hover:bg-red-100 disabled:opacity-50"
          >
            <Trash2 className="h-3.5 w-3.5" />
            {deleting ? "Deleting..." : "Delete Document"}
          </button>
          <button
            type="button"
            onClick={onClose}
            className="rounded border border-zinc-300 bg-white px-3 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
