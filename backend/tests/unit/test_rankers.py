import math

from app.core.inverted_index import InvertedIndex
from app.core.ranker import BM25Ranker, TFIDFRanker, select_top_k
from app.core.text_processor import TextProcessor


def _build_sample_index() -> InvertedIndex:
    tp = TextProcessor(enable_stopwords=True, enable_stemming=False)
    idx = InvertedIndex()
    idx.add_document(1, "d1", "D1", tp.process("search engine ranking"), "2026-01-01T00:00:00Z")
    idx.add_document(2, "d2", "D2", tp.process("search search search engine"), "2026-01-01T00:00:00Z")
    idx.add_document(3, "d3", "D3", tp.process("database storage"), "2026-01-01T00:00:00Z")
    return idx


def test_bm25_exact_formula_and_ordering() -> None:
    idx = _build_sample_index()
    ranker = BM25Ranker(k1=1.5, b=0.75)
    scores = ranker.score(["search"], {1, 2}, idx)

    # N=3, df("search")=2, avgdl=(3+4+2)/3 = 3.0
    idf = math.log(((3 - 2 + 0.5) / (2 + 0.5)) + 1.0)
    expected_d1 = idf * (1 * 2.5) / (1 + 1.5 * (1 - 0.75 + 0.75 * (3 / 3.0)))
    expected_d2 = idf * (3 * 2.5) / (3 + 1.5 * (1 - 0.75 + 0.75 * (4 / 3.0)))

    assert math.isclose(scores[1], expected_d1, rel_tol=1e-9)
    assert math.isclose(scores[2], expected_d2, rel_tol=1e-9)
    assert scores[2] > scores[1]


def test_tfidf_cosine_ordering() -> None:
    idx = _build_sample_index()
    ranker = TFIDFRanker()
    scores = ranker.score(["search"], {1, 2}, idx)

    assert scores[2] > scores[1] > 0.0


def test_select_top_k() -> None:
    scores = {1: 0.2, 2: 0.9, 3: 0.5, 4: 0.7}
    assert select_top_k(scores, 2) == [(2, 0.9), (4, 0.7)]
