from array import array
from dataclasses import dataclass
import json
import sqlite3
from typing import Any
import zlib

from app.core.inverted_index import DocMeta, InvertedIndex, Posting
from app.core.text_processor import ProcessedDocument


def encode_positions(positions: list[int] | tuple[int, ...]) -> bytes:
    """Compress integer positions with array('I') + zlib."""
    arr = array("I", positions)
    return zlib.compress(arr.tobytes(), level=1)


def decode_positions(blob: bytes) -> tuple[int, ...]:
    """Decompress integer positions from SQLite BLOB."""
    arr = array("I")
    arr.frombytes(zlib.decompress(blob))
    return tuple(arr)


@dataclass(slots=True)
class StoredDocument:
    """Full document record from SQLite."""

    id: int
    doc_id: str
    title: str
    content: str
    content_hash: str
    metadata: dict[str, Any]
    doc_length: int
    tf_norm: float
    created_at: str
    updated_at: str


class DuplicateDocumentError(Exception):
    """Raised when a document with the same content hash or doc_id already exists."""


class SQLiteRepository:
    """Data access layer for documents, postings, and search analytics."""

    def __init__(self, db: Any) -> None:
        self.db = db

    def insert_document(
        self,
        doc_id: str,
        title: str,
        content: str,
        content_hash: str,
        metadata: dict[str, Any],
        processed: ProcessedDocument,
        created_at: str,
    ) -> int:
        """Insert a document and its postings in a single transaction."""
        meta_json = json.dumps(metadata, ensure_ascii=False)
        with self.db.transaction() as conn:
            try:
                cur = conn.execute(
                    """
                    INSERT INTO documents (
                        doc_id, title, content, content_hash,
                        metadata_json, doc_length, tf_norm, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        doc_id,
                        title,
                        content,
                        content_hash,
                        meta_json,
                        processed.doc_length,
                        processed.tf_norm,
                        created_at,
                        created_at,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise DuplicateDocumentError(str(exc)) from exc

            doc_int_id = int(cur.lastrowid)
            posting_rows = [
                (term, doc_int_id, len(positions), encode_positions(positions))
                for term, positions in processed.term_positions.items()
            ]
            conn.executemany(
                "INSERT INTO postings (term, doc_int_id, tf, positions) VALUES (?, ?, ?, ?)",
                posting_rows,
            )
            return doc_int_id

    def insert_documents_batch(
        self,
        items: list[tuple[str, str, str, str, dict[str, Any], ProcessedDocument, str]],
    ) -> list[tuple[int, str, str, dict[str, Any], ProcessedDocument, str]]:
        """Batch insert documents and postings in one transaction, skipping duplicates."""
        inserted: list[tuple[int, str, str, dict[str, Any], ProcessedDocument, str]] = []
        posting_rows: list[tuple[str, int, int, bytes]] = []

        with self.db.transaction() as conn:
            for doc_id, title, content, content_hash, metadata, processed, created_at in items:
                meta_json = json.dumps(metadata, ensure_ascii=False)
                try:
                    cur = conn.execute(
                        """
                        INSERT INTO documents (
                            doc_id, title, content, content_hash,
                            metadata_json, doc_length, tf_norm, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            doc_id,
                            title,
                            content,
                            content_hash,
                            meta_json,
                            processed.doc_length,
                            processed.tf_norm,
                            created_at,
                            created_at,
                        ),
                    )
                except sqlite3.IntegrityError:
                    continue

                doc_int_id = int(cur.lastrowid)
                inserted.append((doc_int_id, doc_id, title, metadata, processed, created_at))
                for term, positions in processed.term_positions.items():
                    posting_rows.append(
                        (term, doc_int_id, len(positions), encode_positions(positions))
                    )

            if posting_rows:
                conn.executemany(
                    "INSERT INTO postings (term, doc_int_id, tf, positions) VALUES (?, ?, ?, ?)",
                    posting_rows,
                )

        return inserted

    def get_document_by_doc_id(self, doc_id: str) -> StoredDocument | None:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE doc_id = ?",
                (doc_id,),
            ).fetchone()
            if row is None:
                return None
            return self._row_to_doc(row)

    def get_contents_by_int_ids(self, doc_int_ids: list[int]) -> dict[int, str]:
        if not doc_int_ids:
            return {}
        placeholders = ",".join("?" for _ in doc_int_ids)
        with self.db.transaction() as conn:
            rows = conn.execute(
                f"SELECT id, content FROM documents WHERE id IN ({placeholders})",
                doc_int_ids,
            ).fetchall()
            return {int(r["id"]): str(r["content"]) for r in rows}

    def update_document(
        self,
        doc_id: str,
        title: str,
        content: str,
        content_hash: str,
        metadata: dict[str, Any],
        processed: ProcessedDocument,
        updated_at: str,
    ) -> tuple[int, int] | None:
        """Update document in SQLite and replace its postings. Returns (old_int_id, new_int_id)."""
        meta_json = json.dumps(metadata, ensure_ascii=False)
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT id, created_at FROM documents WHERE doc_id = ?",
                (doc_id,),
            ).fetchone()
            if row is None:
                return None

            old_int_id = int(row["id"])
            created_at = str(row["created_at"])

            # Delete old row (cascades postings) and insert fresh row so internal_id stays monotonic
            conn.execute("DELETE FROM documents WHERE id = ?", (old_int_id,))
            try:
                cur = conn.execute(
                    """
                    INSERT INTO documents (
                        doc_id, title, content, content_hash,
                        metadata_json, doc_length, tf_norm, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        doc_id,
                        title,
                        content,
                        content_hash,
                        meta_json,
                        processed.doc_length,
                        processed.tf_norm,
                        created_at,
                        updated_at,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise DuplicateDocumentError(str(exc)) from exc

            new_int_id = int(cur.lastrowid)
            posting_rows = [
                (term, new_int_id, len(positions), encode_positions(positions))
                for term, positions in processed.term_positions.items()
            ]
            conn.executemany(
                "INSERT INTO postings (term, doc_int_id, tf, positions) VALUES (?, ?, ?, ?)",
                posting_rows,
            )
            return old_int_id, new_int_id

    def delete_document(self, doc_id: str) -> int | None:
        """Delete document by external doc_id. Returns internal id if deleted."""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT id FROM documents WHERE doc_id = ?",
                (doc_id,),
            ).fetchone()
            if row is None:
                return None
            doc_int_id = int(row["id"])
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_int_id,))
            return doc_int_id

    def hydrate_index(self, index: InvertedIndex) -> int:
        """Load all documents and postings from SQLite into the in-memory InvertedIndex."""
        index.clear()
        with self.db.transaction() as conn:
            doc_rows = conn.execute(
                "SELECT id, doc_id, title, metadata_json, doc_length, tf_norm, created_at "
                "FROM documents ORDER BY id ASC"
            ).fetchall()

            doc_terms_tmp: dict[int, list[str]] = {}
            for row in doc_rows:
                doc_int_id = int(row["id"])
                doc_length = int(row["doc_length"])
                index.active_docs[doc_int_id] = DocMeta(
                    doc_int_id=doc_int_id,
                    doc_id=str(row["doc_id"]),
                    title=str(row["title"]),
                    doc_length=doc_length,
                    tf_norm=float(row["tf_norm"]),
                    created_at=str(row["created_at"]),
                    metadata=json.loads(row["metadata_json"]),
                )
                index.total_tokens += doc_length
                doc_terms_tmp[doc_int_id] = []

            posting_rows = conn.execute(
                "SELECT term, doc_int_id, tf, positions FROM postings ORDER BY doc_int_id ASC"
            ).fetchall()

            for row in posting_rows:
                term = str(row["term"])
                doc_int_id = int(row["doc_int_id"])
                if doc_int_id not in index.active_docs:
                    continue
                posting = Posting(
                    doc_id=doc_int_id,
                    tf=int(row["tf"]),
                    positions=decode_positions(row["positions"]),
                )
                index.postings.setdefault(term, []).append(posting)
                index.live_df[term] = index.live_df.get(term, 0) + 1
                doc_terms_tmp[doc_int_id].append(term)

            for doc_int_id, terms in doc_terms_tmp.items():
                index.doc_terms[doc_int_id] = tuple(terms)

        index.index_version += 1
        return len(index.active_docs)

    def iter_all_documents(self) -> list[StoredDocument]:
        """Return all documents (used by naive full-scan benchmark)."""
        with self.db.transaction() as conn:
            rows = conn.execute("SELECT * FROM documents ORDER BY id ASC").fetchall()
            return [self._row_to_doc(r) for r in rows]

    def log_search(
        self,
        query_text: str,
        algorithm: str,
        result_count: int,
        latency_ms: float,
        cache_hit: bool,
        created_at: str,
    ) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO search_logs (
                    query_text, algorithm, result_count, latency_ms, cache_hit, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (query_text, algorithm, result_count, latency_ms, int(cache_hit), created_at),
            )

    def get_analytics(self, limit: int = 20) -> dict[str, Any]:
        with self.db.transaction() as conn:
            recent_rows = conn.execute(
                "SELECT query_text, algorithm, result_count, latency_ms, cache_hit, created_at "
                "FROM search_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()

            top_rows = conn.execute(
                "SELECT query_text, COUNT(*) as count, AVG(latency_ms) as avg_ms "
                "FROM search_logs GROUP BY query_text ORDER BY count DESC LIMIT 10"
            ).fetchall()

            latencies = [
                float(r["latency_ms"])
                for r in conn.execute("SELECT latency_ms FROM search_logs ORDER BY latency_ms ASC").fetchall()
            ]
            algo_rows = conn.execute(
                "SELECT algorithm, COUNT(*) as count FROM search_logs GROUP BY algorithm"
            ).fetchall()

        p50 = 0.0
        p95 = 0.0
        if latencies:
            p50 = latencies[len(latencies) // 2]
            p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]

        return {
            "total_searches": len(latencies),
            "p50_latency_ms": round(p50, 3),
            "p95_latency_ms": round(p95, 3),
            "algorithm_counts": {str(r["algorithm"]): int(r["count"]) for r in algo_rows},
            "top_queries": [
                {
                    "query": str(r["query_text"]),
                    "count": int(r["count"]),
                    "avg_latency_ms": round(float(r["avg_ms"]), 3),
                }
                for r in top_rows
            ],
            "recent_searches": [
                {
                    "query": str(r["query_text"]),
                    "algorithm": str(r["algorithm"]),
                    "result_count": int(r["result_count"]),
                    "latency_ms": round(float(r["latency_ms"]), 3),
                    "cache_hit": bool(r["cache_hit"]),
                    "created_at": str(r["created_at"]),
                }
                for r in recent_rows
            ],
        }

    def suggest_recent_queries(self, prefix: str, limit: int = 5) -> list[str]:
        with self.db.transaction() as conn:
            rows = conn.execute(
                """
                SELECT query_text, COUNT(*) as cnt
                FROM search_logs
                WHERE LOWER(query_text) LIKE ?
                GROUP BY query_text
                ORDER BY cnt DESC
                LIMIT ?
                """,
                (f"{prefix.lower()}%", limit),
            ).fetchall()
            return [str(r["query_text"]) for r in rows]

    def ping(self) -> bool:
        with self.db.transaction() as conn:
            conn.execute("SELECT 1").fetchone()
        return True

    @staticmethod
    def _row_to_doc(row: sqlite3.Row) -> StoredDocument:
        return StoredDocument(
            id=int(row["id"]),
            doc_id=str(row["doc_id"]),
            title=str(row["title"]),
            content=str(row["content"]),
            content_hash=str(row["content_hash"]),
            metadata=json.loads(row["metadata_json"]),
            doc_length=int(row["doc_length"]),
            tf_norm=float(row["tf_norm"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )
