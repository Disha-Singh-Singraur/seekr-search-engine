# Seekr — Mini Search Engine

Seekr is a full-text search engine built from scratch in Python (FastAPI) and React (TypeScript + Tailwind CSS), backed by a custom positional inverted index and SQLite persistence.

## Architecture Overview

```text
+-------------------------------------------------------------------+
|                        React + TypeScript UI                      |
|  SearchBar (Suggestions) | ResultList (Snippets) | AnalyticsView  |
+---------------------------------+---------------------------------+
                                  | REST / JSON (/api/v1)
+---------------------------------v---------------------------------+
|                           FastAPI Layer                           |
|       Validation (Pydantic) | Error Handling | Latency Timing     |
+--------+------------------------+------------------------+--------+
         |                        |                        |
+--------v--------+    +----------v----------+    +--------v--------+
| Ingestion &     |    | Query Engine        |    | Analytics &     |
| Text Pipeline   |    | - Parser (AST)      |    | Cache Layer     |
| - Normalize     |    | - Posting Traversal |    | - LRU Cache     |
| - Tokenize      |    | - BM25 / TF-IDF     |    | - Query Logs    |
| - Stopwords/Stem|    | - Top-K Heap        |    | - Index Stats   |
+--------+--------+    +----------+----------+    +--------+--------+
         |                        |                        |
         +------------+-----------+                        |
                      | (RWLock)                           |
            +---------v---------+                +---------v---------+
            | In-Memory         |                | SQLite (WAL Mode) |
            | Inverted Index    |<-- Recovery -->| - documents       |
            | - dict[term, list]|    & Sync      | - postings        |
            | - doc_stats       |                | - index_meta      |
            | - tombstones      |                | - search_logs     |
            +-------------------+                +-------------------+
```

### Data Flow

1. **Ingestion (`POST /api/v1/documents`, `/bulk`, `/bulk/upload`)**:
   - Computes a SHA-256 hash of `title + content` to reject duplicates (`409` on single ingest, skipped count on bulk).
   - Runs `TextProcessor` to normalize (`NFKC`, lowercase), tokenize, assign 0-based `original_position`s, optionally stem (Porter stemmer), and compute `doc_length` (non-stop-word tokens) and TF-only L2 norm.
   - Persists the document and `zlib`-compressed `array('I')` postings inside a single SQLite transaction, then appends postings to the in-memory `InvertedIndex` under an exclusive write lock.
2. **Search (`GET /api/v1/search`)**:
   - Parses the query string into an AST (`TermNode`, `PhraseNode`, `AndNode`, `OrNode`, `NotNode`).
   - Checks the version-invalidated `QueryCache` (LRU) under a shared read lock.
   - Evaluates the AST against posting lists, applies date/metadata filters, scores surviving candidates with `BM25Ranker` or `TFIDFRanker`, and selects the top-K window via a min-heap (`select_top_k`).
   - Fetches raw `content` from SQLite only for the final page of hits to extract query-centered snippets and highlight spans.
3. **Recovery**:
   - On startup, `SQLiteRepository.hydrate_index()` streams `documents` and `postings` ordered by `id` into `InvertedIndex`.

---

## Inverted Index & Complexity Analysis

Each term maps to a list of `Posting(doc_id: int, tf: int, positions: tuple[int, ...])` entries sorted ascending by internal monotonic `doc_id`.

- **Exact Phrase Verification with Stop-word Filtering:** `original_position` is assigned *before* stop-word filtering and retained in `postings` for all normalized/stemmed tokens (including stop words). Ordinary term/boolean retrieval filters stop words and excludes them from `doc_length` when enabled, while `PhraseNode` verifies contiguous `original_position`s (`pos[i+1] == pos[i] + 1`) across the full phrase sequence (so `"state of the art"` does not match `"state art"`).
- **Tombstone Deletion & Compaction:** Deleting a document removes it from `active_docs` and adds its internal ID to `tombstones` in $O(1)$ time. When `tombstones / total_seen > 0.20`, `compact()` prunes dead postings.

| Operation | Time Complexity | Space Complexity |
| :--- | :--- | :--- |
| Document insert ($L$ tokens, $U$ unique terms) | $O(L)$ | $O(U)$ postings |
| Document delete (tombstone) | $O(U)$ metadata / $O(1)$ posting skip | $O(1)$ |
| Posting intersection (`AND` / phrase, $N \le M$) | $O(N + M)$ or $O(N \log M)$ galloping | $O(N)$ |
| Top-$K$ selection ($R$ candidates) | $O(R \log K)$ | $O(K)$ |
| Cache lookup / invalidation | $O(1)$ | $O(\text{cache\_size})$ |

---

## Ranking Algorithms

### Okapi BM25

$$\text{BM25}(D, Q) = \sum_{t \in Q} \text{IDF}(t) \cdot \frac{\text{tf}_{t,D} \cdot (k_1 + 1)}{\text{tf}_{t,D} + k_1 \cdot \left(1 - b + b \cdot \frac{|D|}{\text{avgdl}}\right)}$$

$$\text{IDF}(t) = \ln\left(\frac{N - \text{df}_t + 0.5}{\text{df}_t + 0.5} + 1\right)$$

Default parameters: $k_1 = 1.5$, $b = 0.75$.

### TF-IDF with Cosine Similarity

- Sublinear term frequency: $\text{tf\_sub}(t, d) = 1 + \ln(\text{tf}_{t,d})$
- Smoothed IDF: $\text{idf}(t) = \ln\left(\frac{N + 1}{\text{df}_t + 1}\right) + 1$
- Cosine similarity:

$$\text{cosine}(q, d) = \frac{\sum_{t \in q \cap d} w_{t,q} \cdot w_{t,d}}{\|q\|_2 \cdot \|d\|_2}$$

---

## Database Schema (SQLite)

- `documents(id, doc_id, title, content, content_hash, metadata_json, doc_length, tf_norm, created_at, updated_at)`
- `postings(term, doc_int_id, tf, positions)` — `PRIMARY KEY (term, doc_int_id)`, `positions` stored as `zlib`-compressed `array('I')`
- `index_meta(key, value)`
- `search_logs(id, query_text, algorithm, result_count, latency_ms, cache_hit, created_at)`

---

## API Endpoints (`/api/v1`)

| Method & Path | Description |
| :--- | :--- |
| `POST /documents` | Ingest a single document (`201`, `409` on duplicate) |
| `POST /documents/bulk` | Bulk ingest JSON array of documents |
| `POST /documents/bulk/upload` | Bulk ingest `.json` or `.csv` multipart file |
| `GET /documents/{doc_id}` | Fetch document content and metadata |
| `PUT /documents/{doc_id}` | Update and atomically re-index document |
| `DELETE /documents/{doc_id}` | Delete document and tombstone postings |
| `GET /search` | Search (`q`, `algorithm`, `page`, `page_size`, `date_from`, `date_to`, `metadata`) |
| `GET /suggest` | Prefix suggestions from vocabulary + recent queries |
| `GET /stats` | Index statistics and cache hit rate |
| `GET /analytics` | Search history, top queries, p50/p95 latency |
| `GET /health` | Database connectivity and indexed document count |

Interactive OpenAPI documentation is available at `/docs` when the backend is running.

---

## Setup & Running

### Local Development

**Backend:**
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### Docker

```bash
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`

### Environment Variables

See `.env.example` (`SEEKR_DB_PATH`, `SEEKR_LOG_LEVEL`, `SEEKR_CACHE_SIZE`, `SEEKR_ENABLE_STOPWORDS`, `SEEKR_ENABLE_STEMMING`, `SEEKR_BM25_K1`, `SEEKR_BM25_B`).

---

## Testing

Run all unit and integration tests from the repository root:

```bash
python -m pytest backend/tests -v
```

---

## Benchmarks

Generated via `python backend/benchmarks/run_benchmarks.py` with synthetic Zipfian-distributed documents (~66 tokens/doc, cache disabled to measure raw retrieval & ranking latency):

| Docs | Ingest (docs/s) | DB Size (MB) | Mem Delta (MB) | BM25 p50 / p95 (ms) | TF-IDF p50 / p95 (ms) | Naive Scan (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 662.8 | 3.41 | 13.46 | 8.895 / 18.667 | 6.752 / 13.120 | 215.22 |
| 10,000 | 617.7 | 34.61 | 72.94 | 34.870 / 52.986 | 31.666 / 55.341 | 2,159.68 |
| 50,000 | 362.5 | 175.06 | 331.57 | 129.411 / 277.902 | 125.733 / 180.888 | 9,542.58 |

At 50,000 documents (3.3M+ tokens), indexed BM25 retrieval is **~74x faster** at median latency than a naive full-document scan.

---

## Known Limitations & Future Improvements

- **Single-node memory:** The inverted index resides in Python process memory; scaling to tens of millions of documents would require sharding or memory-mapped posting segments.
- **TF-IDF document norm:** Precomputed TF-only L2 norms avoid $O(N)$ norm recomputation on incremental writes; exact global IDF-weighted document norms can be refreshed periodically during compaction.
- **Query-time stop-word postings:** Retaining stop-word postings enables exact phrase queries (`"state of the art"`) at the cost of larger posting storage for high-frequency stop words.
