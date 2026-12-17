from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import math
import time
from typing import Any
import uuid

from app.core.cache import QueryCache
from app.core.inverted_index import InvertedIndex
from app.core.locks import RWLock
from app.core.query_parser import (
    AndNode,
    NotNode,
    OrNode,
    PhraseNode,
    QueryNode,
    TermNode,
    parse_query,
)
from app.core.ranker import BM25Ranker, Ranker, TFIDFRanker, select_top_k
from app.core.snippet import extract_snippet
from app.core.text_processor import TextProcessor
from app.db.repository import SQLiteRepository, StoredDocument


def compute_content_hash(title: str, content: str) -> str:
    """Compute SHA-256 hash over normalized title + content for duplicate detection."""
    payload = f"{title.strip()}\n{content.strip()}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class SearchHit:
    doc_id: str
    title: str
    score: float
    snippet: str
    highlights: list[tuple[int, int]]
    metadata: dict[str, Any]
    created_at: str


@dataclass(slots=True)
class SearchResult:
    query: str
    algorithm: str
    total_hits: int
    page: int
    page_size: int
    took_ms: float
    cache_hit: bool
    hits: list[SearchHit]


class SearchEngine:
    """Facade coordinating ingestion, indexing, querying, ranking, caching, and persistence."""

    def __init__(
        self,
        repository: SQLiteRepository,
        enable_stopwords: bool = True,
        enable_stemming: bool = False,
        bm25_k1: float = 1.5,
        bm25_b: float = 0.75,
        cache_size: int = 256,
        compaction_ratio: float = 0.20,
    ) -> None:
        self.repo = repository
        self.text_processor = TextProcessor(
            enable_stopwords=enable_stopwords,
            enable_stemming=enable_stemming,
        )
        self.index = InvertedIndex(compaction_ratio=compaction_ratio)
        self.lock = RWLock()
        self.cache = QueryCache(max_size=cache_size)
        self.rankers: dict[str, Ranker] = {
            "bm25": BM25Ranker(k1=bm25_k1, b=bm25_b),
            "tfidf": TFIDFRanker(),
        }

    def hydrate_from_db(self) -> int:
        """Load persisted documents and postings into memory on startup."""
        with self.lock.write_lock():
            count = self.repo.hydrate_index(self.index)
            self.cache.clear()
            return count

    def ingest_document(
        self,
        title: str,
        content: str,
        metadata: dict[str, Any] | None = None,
        doc_id: str | None = None,
    ) -> StoredDocument:
        """Validate, deduplicate, persist, and index a single document."""
        ext_id = doc_id or str(uuid.uuid4())
        meta = metadata or {}
        content_hash = compute_content_hash(title, content)
        processed = self.text_processor.process(f"{title}\n{content}")
        now = utc_now_iso()

        with self.lock.write_lock():
            doc_int_id = self.repo.insert_document(
                doc_id=ext_id,
                title=title,
                content=content,
                content_hash=content_hash,
                metadata=meta,
                processed=processed,
                created_at=now,
            )
            self.index.add_document(
                doc_int_id=doc_int_id,
                doc_id=ext_id,
                title=title,
                processed=processed,
                created_at=now,
                metadata=meta,
            )

        return StoredDocument(
            id=doc_int_id,
            doc_id=ext_id,
            title=title,
            content=content,
            content_hash=content_hash,
            metadata=meta,
            doc_length=processed.doc_length,
            tf_norm=processed.tf_norm,
            created_at=now,
            updated_at=now,
        )

    def ingest_bulk(
        self,
        docs: list[dict[str, Any]],
    ) -> dict[str, int]:
        """Batch ingest documents, returning counts of ingested and duplicate items."""
        now = utc_now_iso()
        prepared: list[tuple[str, str, str, str, dict[str, Any], Any, str]] = []
        seen_hashes: set[str] = set()
        skipped_in_batch = 0

        for item in docs:
            title = str(item["title"])
            content = str(item["content"])
            content_hash = compute_content_hash(title, content)
            if content_hash in seen_hashes:
                skipped_in_batch += 1
                continue
            seen_hashes.add(content_hash)

            ext_id = str(item.get("doc_id") or uuid.uuid4())
            meta = item.get("metadata") or {}
            processed = self.text_processor.process(f"{title}\n{content}")
            prepared.append((ext_id, title, content, content_hash, meta, processed, now))

        with self.lock.write_lock():
            inserted = self.repo.insert_documents_batch(prepared)
            for doc_int_id, ext_id, title, meta, processed, created_at in inserted:
                self.index.add_document(
                    doc_int_id=doc_int_id,
                    doc_id=ext_id,
                    title=title,
                    processed=processed,
                    created_at=created_at,
                    metadata=meta,
                )

        ingested_count = len(inserted)
        duplicate_count = len(docs) - ingested_count
        return {"ingested": ingested_count, "duplicates": duplicate_count}

    def get_document(self, doc_id: str) -> StoredDocument | None:
        return self.repo.get_document_by_doc_id(doc_id)

    def update_document(
        self,
        doc_id: str,
        title: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> StoredDocument | None:
        meta = metadata or {}
        content_hash = compute_content_hash(title, content)
        processed = self.text_processor.process(f"{title}\n{content}")
        now = utc_now_iso()

        with self.lock.write_lock():
            ids = self.repo.update_document(
                doc_id=doc_id,
                title=title,
                content=content,
                content_hash=content_hash,
                metadata=meta,
                processed=processed,
                updated_at=now,
            )
            if ids is None:
                return None
            old_int_id, new_int_id = ids
            self.index.remove_document(old_int_id)
            self.index.add_document(
                doc_int_id=new_int_id,
                doc_id=doc_id,
                title=title,
                processed=processed,
                created_at=now,
                metadata=meta,
            )
        return self.repo.get_document_by_doc_id(doc_id)

    def delete_document(self, doc_id: str) -> bool:
        with self.lock.write_lock():
            doc_int_id = self.repo.delete_document(doc_id)
            if doc_int_id is None:
                return False
            self.index.remove_document(doc_int_id)
            return True

    def search(
        self,
        query: str,
        algorithm: str = "bm25",
        page: int = 1,
        page_size: int = 10,
        date_from: str | None = None,
        date_to: str | None = None,
        metadata_filter: dict[str, str] | None = None,
        log_query: bool = True,
    ) -> SearchResult:
        """Execute an indexed search query with caching, filtering, and ranking."""
        if algorithm not in self.rankers:
            raise ValueError(f"Unsupported ranking algorithm: {algorithm}")

        start = time.perf_counter()
        ast = parse_query(query)
        scoring_terms = self._extract_positive_terms(ast)
        meta_key = tuple(sorted((metadata_filter or {}).items()))

        with self.lock.read_lock():
            cache_key = (
                query.strip(),
                algorithm,
                page,
                page_size,
                date_from,
                date_to,
                meta_key,
                self.index.index_version,
            )
            cached: SearchResult | None = self.cache.get(cache_key)
            if cached is not None:
                elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
                if log_query:
                    self.repo.log_search(
                        query, algorithm, cached.total_hits, elapsed_ms, True, utc_now_iso()
                    )
                return SearchResult(
                    query=cached.query,
                    algorithm=cached.algorithm,
                    total_hits=cached.total_hits,
                    page=cached.page,
                    page_size=cached.page_size,
                    took_ms=elapsed_ms,
                    cache_hit=True,
                    hits=cached.hits,
                )

            candidate_ids = self._evaluate_ast(ast)
            if date_from or date_to or metadata_filter:
                candidate_ids = self._filter_candidates(
                    candidate_ids, date_from, date_to, metadata_filter
                )

            total_hits = len(candidate_ids)
            offset = (page - 1) * page_size
            ranker = self.rankers[algorithm]

            if total_hits == 0 or offset >= total_hits:
                top_pairs: list[tuple[int, float]] = []
            else:
                scores = ranker.score(scoring_terms, candidate_ids, self.index)
                top_k = select_top_k(scores, offset + page_size)
                top_pairs = top_k[offset : offset + page_size]

            page_int_ids = [doc_int_id for doc_int_id, _ in top_pairs]
            contents = self.repo.get_contents_by_int_ids(page_int_ids)

            raw_highlight_terms = self._extract_highlight_terms(ast)
            hits: list[SearchHit] = []
            for doc_int_id, score in top_pairs:
                meta = self.index.active_docs[doc_int_id]
                raw_content = contents.get(doc_int_id, "")
                snippet_text, highlights = extract_snippet(raw_content, raw_highlight_terms)
                hits.append(
                    SearchHit(
                        doc_id=meta.doc_id,
                        title=meta.title,
                        score=round(score, 6),
                        snippet=snippet_text,
                        highlights=highlights,
                        metadata=meta.metadata,
                        created_at=meta.created_at,
                    )
                )

            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
            result = SearchResult(
                query=query,
                algorithm=algorithm,
                total_hits=total_hits,
                page=page,
                page_size=page_size,
                took_ms=elapsed_ms,
                cache_hit=False,
                hits=hits,
            )
            self.cache.put(cache_key, result)

        if log_query:
            self.repo.log_search(query, algorithm, total_hits, elapsed_ms, False, utc_now_iso())

        return result

    def naive_scan_search(
        self,
        query: str,
        algorithm: str = "bm25",
        page: int = 1,
        page_size: int = 10,
    ) -> SearchResult:
        """Baseline full-document linear scan without using the inverted index."""
        start = time.perf_counter()
        terms = self.text_processor.process_query_terms(query)
        docs = self.repo.iter_all_documents()
        n_docs = len(docs)
        if n_docs == 0 or not terms:
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
            return SearchResult(query, algorithm, 0, page, page_size, elapsed_ms, False, [])

        # Scan every document from scratch
        doc_tfs: list[tuple[StoredDocument, dict[str, int], int]] = []
        df_map: dict[str, int] = {t: 0 for t in terms}
        total_len = 0

        for doc in docs:
            processed = self.text_processor.process(f"{doc.title}\n{doc.content}")
            total_len += processed.doc_length
            tf_map: dict[str, int] = {}
            for t in set(terms):
                positions = processed.term_positions.get(t)
                if positions:
                    tf_map[t] = len(positions)
                    df_map[t] += 1
            if tf_map:
                doc_tfs.append((doc, tf_map, processed.doc_length))

        avgdl = total_len / n_docs if n_docs else 1.0
        scored: list[tuple[StoredDocument, float]] = []
        for doc, tf_map, doc_len in doc_tfs:
            score = 0.0
            if algorithm == "bm25":
                k1, b = 1.5, 0.75
                for t, tf in tf_map.items():
                    df = df_map[t]
                    idf = math.log(((n_docs - df + 0.5) / (df + 0.5)) + 1.0)
                    denom = tf + k1 * (1.0 - b + b * (doc_len / avgdl))
                    score += idf * ((tf * (k1 + 1.0)) / denom)
            else:
                for t, tf in tf_map.items():
                    df = df_map[t]
                    idf = math.log((n_docs + 1.0) / (df + 1.0)) + 1.0
                    score += (1.0 + math.log(tf)) * idf
                if doc.tf_norm > 0:
                    score /= doc.tf_norm
            scored.append((doc, score))

        scored.sort(key=lambda item: -item[1])
        offset = (page - 1) * page_size
        page_slice = scored[offset : offset + page_size]
        hits = [
            SearchHit(
                doc_id=doc.doc_id,
                title=doc.title,
                score=round(score, 6),
                snippet=extract_snippet(doc.content, terms)[0],
                highlights=extract_snippet(doc.content, terms)[1],
                metadata=doc.metadata,
                created_at=doc.created_at,
            )
            for doc, score in page_slice
        ]
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
        return SearchResult(query, algorithm, len(scored), page, page_size, elapsed_ms, False, hits)

    def suggest(self, prefix: str, limit: int = 8) -> list[str]:
        clean = prefix.strip().lower()
        if not clean:
            return []
        recent = self.repo.suggest_recent_queries(clean, limit=limit)
        with self.lock.read_lock():
            vocab = self.index.suggest_terms(clean, limit=limit)
        merged: list[str] = []
        seen: set[str] = set()
        for item in recent + vocab:
            if item not in seen:
                seen.add(item)
                merged.append(item)
            if len(merged) >= limit:
                break
        return merged

    def get_stats(self) -> dict[str, Any]:
        with self.lock.read_lock():
            total_seen = self.index.total_docs + len(self.index.tombstones)
            tombstone_ratio = (
                len(self.index.tombstones) / total_seen if total_seen > 0 else 0.0
            )
            return {
                "total_docs": self.index.total_docs,
                "vocabulary_size": self.index.vocabulary_size,
                "total_tokens": self.index.total_tokens,
                "avg_doc_length": round(self.index.avg_doc_length, 2),
                "tombstone_count": len(self.index.tombstones),
                "tombstone_ratio": round(tombstone_ratio, 4),
                "cache_hit_rate": round(self.cache.hit_rate, 4),
                "cache_hits": self.cache.hits,
                "cache_misses": self.cache.misses,
                "index_version": self.index.index_version,
            }

    def _evaluate_ast(self, node: QueryNode) -> set[int]:
        if isinstance(node, TermNode):
            terms = self.text_processor.process_query_terms(node.term)
            if not terms:
                return set()
            if len(terms) == 1:
                return {p.doc_id for p in self.index.get_postings(terms[0])}
            result: set[int] = set()
            for t in terms:
                result.update(p.doc_id for p in self.index.get_postings(t))
            return result

        if isinstance(node, PhraseNode):
            phrase_terms = self.text_processor.process_phrase_terms(node.terms[0])
            return set(self.index.phrase_match(phrase_terms))

        if isinstance(node, AndNode):
            left = self._evaluate_ast(node.left)
            if not left:
                return set()
            if isinstance(node.right, NotNode):
                excluded = self._evaluate_ast(node.right.child)
                return left - excluded
            right = self._evaluate_ast(node.right)
            return left & right

        if isinstance(node, OrNode):
            return self._evaluate_ast(node.left) | self._evaluate_ast(node.right)

        if isinstance(node, NotNode):
            excluded = self._evaluate_ast(node.child)
            return set(self.index.active_docs.keys()) - excluded

        return set()

    def _extract_positive_terms(self, node: QueryNode) -> list[str]:
        if isinstance(node, TermNode):
            return self.text_processor.process_query_terms(node.term)
        if isinstance(node, PhraseNode):
            terms = self.text_processor.process_query_terms(node.terms[0])
            return terms if terms else self.text_processor.process_phrase_terms(node.terms[0])
        if isinstance(node, (AndNode, OrNode)):
            return self._extract_positive_terms(node.left) + self._extract_positive_terms(node.right)
        if isinstance(node, NotNode):
            return []
        return []

    def _extract_highlight_terms(self, node: QueryNode) -> list[str]:
        if isinstance(node, TermNode):
            return [tok for tok, _ in self.text_processor.tokenize_with_positions(node.term) if not self.text_processor.is_stopword(tok)]
        if isinstance(node, PhraseNode):
            return [tok for tok, _ in self.text_processor.tokenize_with_positions(node.terms[0])]
        if isinstance(node, (AndNode, OrNode)):
            return self._extract_highlight_terms(node.left) + self._extract_highlight_terms(node.right)
        return []

    def _filter_candidates(
        self,
        candidate_ids: set[int],
        date_from: str | None,
        date_to: str | None,
        metadata_filter: dict[str, str] | None,
    ) -> set[int]:
        filtered: set[int] = set()
        for doc_int_id in candidate_ids:
            meta = self.index.active_docs.get(doc_int_id)
            if meta is None:
                continue
            if date_from and meta.created_at < date_from:
                continue
            if date_to and meta.created_at > date_to:
                continue
            if metadata_filter:
                if any(str(meta.metadata.get(k)) != str(v) for k, v in metadata_filter.items()):
                    continue
            filtered.add(doc_int_id)
        return filtered
