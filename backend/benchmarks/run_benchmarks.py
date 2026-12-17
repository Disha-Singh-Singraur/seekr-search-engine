import os
from pathlib import Path
import statistics
import sys
import tempfile
import time

import psutil

# Ensure backend/ is on sys.path when invoked directly
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.engine import SearchEngine
from app.db.database import Database
from app.db.repository import SQLiteRepository
from benchmarks.dataset_generator import generate_corpus

QUERIES = [
    "search",
    "distributed index",
    "bm25 ranking",
    '"state of the art"',
    "python AND fastapi -java",
    "(sqlite OR database) AND transaction",
    "latency throughput cache",
    "binary tree complexity",
]


def percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, int(len(sorted_vals) * p))
    return sorted_vals[idx]


def run_suite(num_docs: int) -> dict:
    process = psutil.Process(os.getpid())
    corpus = generate_corpus(num_docs=num_docs)

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, f"bench_{num_docs}.db")
        db = Database(db_path)
        repo = SQLiteRepository(db)
        engine = SearchEngine(repo, cache_size=0)  # disable cache for raw retrieval latency

        rss_before = process.memory_info().rss
        t0 = time.perf_counter()
        batch_size = 1000
        for start in range(0, num_docs, batch_size):
            engine.ingest_bulk(corpus[start : start + batch_size])
        ingest_secs = time.perf_counter() - t0
        rss_after = process.memory_info().rss

        db_size_mb = os.path.getsize(db_path) / (1024 * 1024)
        mem_delta_mb = max(0.0, (rss_after - rss_before) / (1024 * 1024))
        total_tokens = engine.index.total_tokens

        # Measure BM25 and TF-IDF indexed search (repeat queries 3x for stable percentiles)
        bm25_latencies: list[float] = []
        tfidf_latencies: list[float] = []
        for _ in range(3):
            for q in QUERIES:
                res_b = engine.search(q, algorithm="bm25", log_query=False)
                bm25_latencies.append(res_b.took_ms)
                res_t = engine.search(q, algorithm="tfidf", log_query=False)
                tfidf_latencies.append(res_t.took_ms)

        bm25_latencies.sort()
        tfidf_latencies.sort()

        # Measure naive full-document scan on a single-term query
        naive_latencies: list[float] = []
        naive_queries = ["search", "distributed index", "sqlite"] if num_docs <= 10000 else ["search"]
        for q in naive_queries:
            res_n = engine.naive_scan_search(q, algorithm="bm25")
            naive_latencies.append(res_n.took_ms)

        return {
            "docs": num_docs,
            "total_tokens": total_tokens,
            "ingest_secs": round(ingest_secs, 2),
            "docs_per_sec": round(num_docs / ingest_secs, 1),
            "tokens_per_sec": round(total_tokens / ingest_secs, 1),
            "mem_delta_mb": round(mem_delta_mb, 2),
            "db_size_mb": round(db_size_mb, 2),
            "bm25_mean_ms": round(statistics.mean(bm25_latencies), 3),
            "bm25_p50_ms": round(statistics.median(bm25_latencies), 3),
            "bm25_p95_ms": round(percentile(bm25_latencies, 0.95), 3),
            "tfidf_mean_ms": round(statistics.mean(tfidf_latencies), 3),
            "tfidf_p50_ms": round(statistics.median(tfidf_latencies), 3),
            "tfidf_p95_ms": round(percentile(tfidf_latencies, 0.95), 3),
            "naive_mean_ms": round(statistics.mean(naive_latencies), 2),
        }


def main() -> None:
    sizes = [1000, 10000, 50000]
    results = []
    for size in sizes:
        print(f"Running benchmark for {size:,} documents...", flush=True)
        res = run_suite(size)
        results.append(res)
        print(res, flush=True)

    print("\n--- Markdown Summary ---")
    print(
        "| Docs | Ingest (docs/s) | DB Size (MB) | Mem Delta (MB) | "
        "BM25 p50/p95 (ms) | TF-IDF p50/p95 (ms) | Naive Scan (ms) |"
    )
    print("| ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for r in results:
        print(
            f"| {r['docs']:,} | {r['docs_per_sec']:,} | {r['db_size_mb']} | {r['mem_delta_mb']} | "
            f"{r['bm25_p50_ms']} / {r['bm25_p95_ms']} | {r['tfidf_p50_ms']} / {r['tfidf_p95_ms']} | "
            f"{r['naive_mean_ms']} |"
        )


if __name__ == "__main__":
    main()
