from app.core.inverted_index import InvertedIndex
from app.core.text_processor import TextProcessor


def test_add_remove_and_compaction() -> None:
    tp = TextProcessor(enable_stopwords=True, enable_stemming=False)
    index = InvertedIndex(compaction_ratio=0.30)

    index.add_document(1, "d1", "Doc 1", tp.process("distributed search engine"), "2026-01-01T00:00:00Z")
    index.add_document(2, "d2", "Doc 2", tp.process("distributed database"), "2026-01-01T00:00:00Z")

    assert index.total_docs == 2
    assert index.get_df("distributed") == 2
    assert index.get_df("search") == 1

    # Remove doc 1 (1/2 = 0.50 > 0.30 -> triggers compaction)
    assert index.remove_document(1) is True
    assert index.total_docs == 1
    assert index.get_df("distributed") == 1
    assert index.get_df("search") == 0
    assert len(index.tombstones) == 0
    assert "search" not in index.postings


def test_exact_phrase_match_with_stopwords() -> None:
    tp = TextProcessor(enable_stopwords=True, enable_stemming=False)
    index = InvertedIndex()

    index.add_document(1, "d1", "Exact", tp.process("This is state of the art technology"), "2026-01-01T00:00:00Z")
    index.add_document(2, "d2", "Missing Stopwords", tp.process("This is state art technology"), "2026-01-01T00:00:00Z")
    index.add_document(3, "d3", "Different Stopword", tp.process("This is state in the art technology"), "2026-01-01T00:00:00Z")

    phrase_terms = tp.process_phrase_terms("state of the art")
    assert index.phrase_match(phrase_terms) == [1]


def test_intersect_doc_ids_galloping_and_linear() -> None:
    small = [2, 10, 500]
    large = list(range(1, 600))
    assert InvertedIndex.intersect_doc_ids([small, large]) == [2, 10, 500]
    assert InvertedIndex.intersect_doc_ids([[1, 2, 3], [2, 3, 4], [3, 4, 5]]) == [3]
