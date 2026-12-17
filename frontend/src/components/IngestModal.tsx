import { useState } from "react";
import { Upload } from "lucide-react";
import { api } from "../api/client";

interface IngestViewProps {
  onIngested: () => void;
}

export function IngestView({ onIngested }: IngestViewProps) {
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [metadataText, setMetadataText] = useState("{}");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [bulkStatus, setBulkStatus] = useState<string | null>(null);
  const [bulkError, setBulkError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  const handleSingleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    setErrorMsg(null);

    let parsedMeta: Record<string, unknown> = {};
    if (metadataText.trim()) {
      try {
        const obj = JSON.parse(metadataText);
        if (typeof obj !== "object" || obj === null || Array.isArray(obj)) {
          throw new Error("Metadata must be a JSON object");
        }
        parsedMeta = obj;
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : "Invalid metadata JSON");
        return;
      }
    }

    setSubmitting(true);
    try {
      const doc = await api.ingestDocument({ title, content, metadata: parsedMeta });
      setStatusMsg(`Indexed document ${doc.doc_id} (${doc.doc_length} tokens).`);
      setTitle("");
      setContent("");
      setMetadataText("{}");
      onIngested();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Ingestion failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBulkStatus(null);
    setBulkError(null);
    setUploading(true);
    try {
      const res = await api.uploadBulkFile(file);
      setBulkStatus(
        `Processed ${file.name}: ${res.ingested} ingested, ${res.duplicates} duplicates skipped, ${res.failed} failed.`
      );
      onIngested();
    } catch (err) {
      setBulkError(err instanceof Error ? err.message : "Bulk upload failed");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="rounded-md border border-zinc-200 bg-white p-5">
        <h2 className="text-sm font-semibold text-zinc-900">Ingest Single Document</h2>
        <p className="mt-0.5 text-xs text-zinc-500">
          Tokenizes, indexes positions, and persists to SQLite.
        </p>

        <form onSubmit={handleSingleSubmit} className="mt-4 space-y-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-700">Title</label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Document title"
              className="w-full rounded border border-zinc-300 px-3 py-1.5 text-sm focus:border-zinc-900 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-700">Content</label>
            <textarea
              required
              rows={6}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="Full document text..."
              className="w-full rounded border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-700">
              Metadata (JSON)
            </label>
            <input
              type="text"
              value={metadataText}
              onChange={(e) => setMetadataText(e.target.value)}
              className="w-full rounded border border-zinc-300 px-3 py-1.5 font-mono text-xs focus:border-zinc-900 focus:outline-none"
            />
          </div>

          {errorMsg && <p className="text-xs text-red-600">{errorMsg}</p>}
          {statusMsg && <p className="font-mono text-xs text-emerald-700">{statusMsg}</p>}

          <button
            type="submit"
            disabled={submitting}
            className="rounded-md bg-zinc-900 px-4 py-2 text-xs font-medium text-white hover:bg-zinc-800 disabled:opacity-50"
          >
            {submitting ? "Indexing..." : "Index Document"}
          </button>
        </form>
      </section>

      <section className="rounded-md border border-zinc-200 bg-white p-5">
        <h2 className="text-sm font-semibold text-zinc-900">Bulk Dataset Upload</h2>
        <p className="mt-0.5 text-xs text-zinc-500">
          Upload a <code className="font-mono">.json</code> array or{" "}
          <code className="font-mono">.csv</code> file with <code className="font-mono">title</code>{" "}
          and <code className="font-mono">content</code> columns.
        </p>

        <label className="mt-4 flex cursor-pointer flex-col items-center justify-center rounded-md border border-dashed border-zinc-300 bg-zinc-50 px-4 py-10 text-center hover:border-zinc-400">
          <Upload className="mb-2 h-5 w-5 text-zinc-400" />
          <span className="text-xs font-medium text-zinc-700">
            {uploading ? "Uploading and indexing..." : "Select .json or .csv file"}
          </span>
          <input
            type="file"
            accept=".json,.csv"
            onChange={handleFileChange}
            disabled={uploading}
            className="hidden"
          />
        </label>

        {bulkError && <p className="mt-3 text-xs text-red-600">{bulkError}</p>}
        {bulkStatus && <p className="mt-3 font-mono text-xs text-emerald-700">{bulkStatus}</p>}
      </section>
    </div>
  );
}
