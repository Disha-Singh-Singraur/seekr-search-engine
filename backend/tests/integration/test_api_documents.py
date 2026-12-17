from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _make_client(tmp_path) -> TestClient:
    cfg = Settings(db_path=str(tmp_path / "api_docs.db"))
    app = create_app(cfg)
    return TestClient(app)


def test_single_document_crud_and_duplicate_conflict(tmp_path) -> None:
    with _make_client(tmp_path) as client:
        r = client.post(
            "/api/v1/documents",
            json={
                "title": "FastAPI Guide",
                "content": "FastAPI is a modern Python web framework.",
                "metadata": {"author": "dev", "lang": "en"},
            },
        )
        assert r.status_code == 201
        doc = r.json()
        doc_id = doc["doc_id"]
        assert doc["title"] == "FastAPI Guide"

        # Duplicate should return 409
        dup = client.post(
            "/api/v1/documents",
            json={
                "title": "FastAPI Guide",
                "content": "FastAPI is a modern Python web framework.",
            },
        )
        assert dup.status_code == 409

        # Get document
        get_r = client.get(f"/api/v1/documents/{doc_id}")
        assert get_r.status_code == 200
        assert get_r.json()["metadata"]["author"] == "dev"

        # Update document
        upd_r = client.put(
            f"/api/v1/documents/{doc_id}",
            json={
                "title": "FastAPI Advanced",
                "content": "FastAPI supports async lifespan and dependency injection.",
                "metadata": {"author": "dev", "lang": "en"},
            },
        )
        assert upd_r.status_code == 200
        assert upd_r.json()["title"] == "FastAPI Advanced"

        # Delete document
        del_r = client.delete(f"/api/v1/documents/{doc_id}")
        assert del_r.status_code == 204
        assert client.get(f"/api/v1/documents/{doc_id}").status_code == 404


def test_bulk_json_and_csv_upload(tmp_path) -> None:
    with _make_client(tmp_path) as client:
        r = client.post(
            "/api/v1/documents/bulk",
            json={
                "documents": [
                    {"title": "Doc A", "content": "Inverted index fundamentals"},
                    {"title": "Doc B", "content": "BM25 ranking formula"},
                    {"title": "Doc A", "content": "Inverted index fundamentals"},  # dup
                ]
            },
        )
        assert r.status_code == 200
        assert r.json() == {"ingested": 2, "duplicates": 1, "failed": 0}

        csv_payload = "title,content,topic\nDoc C,SQLite WAL mode,db\nDoc D,Cosine similarity,ir\n"
        upload_r = client.post(
            "/api/v1/documents/bulk/upload",
            files={"file": ("corpus.csv", csv_payload.encode("utf-8"), "text/csv")},
        )
        assert upload_r.status_code == 200
        assert upload_r.json() == {"ingested": 2, "duplicates": 0, "failed": 0}
