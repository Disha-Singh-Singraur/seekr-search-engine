import heapq
import math
from typing import Protocol

from app.core.inverted_index import InvertedIndex


class Ranker(Protocol):
    """Protocol for relevance scoring algorithms."""

    name: str

    def score(
        self,
        query_terms: list[str],
        candidate_doc_ids: set[int],
        index: InvertedIndex,
    ) -> dict[int, float]:
        """Compute relevance scores for candidate_doc_ids."""
        ...


class BM25Ranker:
    """Okapi BM25 relevance ranker."""

    name = "bm25"

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b

    def score(
        self,
        query_terms: list[str],
        candidate_doc_ids: set[int],
        index: InvertedIndex,
    ) -> dict[int, float]:
        if not candidate_doc_ids or not query_terms or index.total_docs == 0:
            return {}

        n_docs = index.total_docs
        avgdl = index.avg_doc_length or 1.0
        scores: dict[int, float] = {doc_id: 0.0 for doc_id in candidate_doc_ids}

        for term in dict.fromkeys(query_terms):
            df = index.get_df(term)
            if df == 0:
                continue
            # Robertson-Sparck Jones IDF with +1 floor so IDF is always non-negative
            idf = math.log(((n_docs - df + 0.5) / (df + 0.5)) + 1.0)
            for posting in index.get_postings(term):
                doc_id = posting.doc_id
                if doc_id not in candidate_doc_ids:
                    continue
                doc_len = index.active_docs[doc_id].doc_length
                tf = posting.tf
                denom = tf + self.k1 * (1.0 - self.b + self.b * (doc_len / avgdl))
                scores[doc_id] += idf * ((tf * (self.k1 + 1.0)) / denom)

        return scores


class TFIDFRanker:
    """Sublinear TF-IDF ranker with cosine similarity normalization."""

    name = "tfidf"

    def score(
        self,
        query_terms: list[str],
        candidate_doc_ids: set[int],
        index: InvertedIndex,
    ) -> dict[int, float]:
        if not candidate_doc_ids or not query_terms or index.total_docs == 0:
            return {}

        n_docs = index.total_docs
        query_tf: dict[str, int] = {}
        for term in query_terms:
            query_tf[term] = query_tf.get(term, 0) + 1

        query_weights: dict[str, float] = {}
        for term, tf in query_tf.items():
            df = index.get_df(term)
            if df == 0:
                continue
            tf_sub = 1.0 + math.log(tf)
            idf = math.log((n_docs + 1.0) / (df + 1.0)) + 1.0
            query_weights[term] = tf_sub * idf

        query_norm = math.sqrt(sum(w * w for w in query_weights.values()))
        if query_norm == 0.0:
            return {doc_id: 0.0 for doc_id in candidate_doc_ids}

        dot_products: dict[int, float] = {doc_id: 0.0 for doc_id in candidate_doc_ids}
        for term, q_weight in query_weights.items():
            df = index.get_df(term)
            idf = math.log((n_docs + 1.0) / (df + 1.0)) + 1.0
            for posting in index.get_postings(term):
                doc_id = posting.doc_id
                if doc_id not in candidate_doc_ids:
                    continue
                d_weight = (1.0 + math.log(posting.tf)) * idf
                dot_products[doc_id] += q_weight * d_weight

        scores: dict[int, float] = {}
        for doc_id, dot in dot_products.items():
            doc_norm = index.active_docs[doc_id].tf_norm
            if doc_norm > 0.0:
                scores[doc_id] = dot / (query_norm * doc_norm)
            else:
                scores[doc_id] = 0.0
        return scores


def select_top_k(scores: dict[int, float], k: int) -> list[tuple[int, float]]:
    """Return top-k (doc_id, score) pairs sorted descending by score in O(R log K)."""
    if k <= 0 or not scores:
        return []
    if k >= len(scores):
        return sorted(scores.items(), key=lambda item: (-item[1], item[0]))

    # Min-heap keyed by (score, -doc_id) so ties break deterministically by smaller doc_id
    heap: list[tuple[float, int]] = []
    for doc_id, score in scores.items():
        entry = (score, -doc_id)
        if len(heap) < k:
            heapq.heappush(heap, entry)
        elif entry > heap[0]:
            heapq.heapreplace(heap, entry)

    top = [(-neg_id, score) for score, neg_id in heap]
    top.sort(key=lambda item: (-item[1], item[0]))
    return top
