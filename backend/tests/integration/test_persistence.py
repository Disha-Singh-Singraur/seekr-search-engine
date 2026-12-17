import pytest

from app.core.engine import SearchEngine
from app.db.database import Database
from app.db.repository import DuplicateDocumentError, SQLiteRepository


def test_engine_persistence_and_hydration(tmp_path) -> None:
    db_file = str(tmp_path / "test_seekr.db")

    # Session 1: ingest, update, delete
    db1 = Database(db_file)
    engine1 = SearchEngine(SQLiteRepository(db1))
    d1 = engine1.ingest_document(
        "Inverted Index Architecture",
        "An inverted index maps terms to posting lists for state of the art search.",
        metadata={"topic": "ir"},
    )
    d2 = engine1.ingest_document(
        "SQLite Storage",
        "SQLite WAL mode provides durable transactions.",
        metadata={"topic": "db"},
    )

    with pytest.raises(DuplicateDocumentError):
        engine1.ingest_document(
            "Inverted Index Architecture",
            "An inverted index maps terms to posting lists for state of the art search.",
        )

    res1 = engine1.search('"state of the art"', algorithm="bm25")
    assert res1.total_hits == 1
    assert res1.hits[0].doc_id == d1.doc_id

    # Session 2: fresh engine instance hydrated from SQLite
    db2 = Database(db_file)
    engine2 = SearchEngine(SQLiteRepository(db2))
    hydrated_count = engine2.hydrate_from_db()
    assert hydrated_count == 2

    res2 = engine2.search('"state of the art"', algorithm="bm25")
    assert res2.total_hits == 1
    assert res2.hits[0].doc_id == d1.doc_id
    assert res2.hits[0].score == res1.hits[0].score

    # Verify update and delete persist
    engine2.delete_document(d2.doc_id)
    assert engine2.search("sqlite").total_hits == 0

    db3 = Database(db_file)
    engine3 = SearchEngine(SQLiteRepository(db3))
    assert engine3.hydrate_from_db() == 1
    assert engine3.search("sqlite").total_hits == 0


def test_cache_invalidation_on_mutation(tmp_path) -> None:
    db = Database(str(tmp_path / "cache_test.db"))
    engine = SearchEngine(SQLiteRepository(db))
    engine.ingest_document("First", "python search engine")

    r1 = engine.search("python")
    assert r1.cache_hit is False
    assert r1.total_hits == 1

    r2 = engine.search("python")
    assert r2.cache_hit is True
    assert r2.total_hits == 1

    # Adding a new matching doc increments index_version -> invalidates cache
    engine.ingest_document("Second", "python inverted index")
    r3 = engine.search("python")
    assert r3.cache_hit is False
    assert r3.total_hits == 2
