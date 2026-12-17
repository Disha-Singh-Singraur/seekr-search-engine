import json

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_search_boolean_phrase_filtering_and_analytics(tmp_path) -> None:
    cfg = Settings(db_path=str(tmp_path / "api_search.db"))
    with TestClient(create_app(cfg)) as client:
        client.post(
            "/api/v1/documents/bulk",
            json={
                "documents": [
                    {
                        "title": "State of the Art IR",
                        "content": "Modern engines use state of the art BM25 ranking and inverted index structures.",
                        "metadata": {"category": "search"},
                    },
                    {
                        "title": "State Art Museum",
                        "content": "The state art gallery hosts classical paintings and sculptures.",
                        "metadata": {"category": "art"},
                    },
                    {
                        "title": "Python Search",
                        "content": "Building an inverted index in Python without Java dependencies.",
                        "metadata": {"category": "search"},
                    },
                ]
            },
        )

        # Exact phrase with stop words must only match Doc 1
        phrase_r = client.get('/api/v1/search?q="state of the art"&algorithm=bm25')
        assert phrase_r.status_code == 200
        data = phrase_r.json()
        assert data["total_hits"] == 1
        assert data["hits"][0]["title"] == "State of the Art IR"
        assert len(data["hits"][0]["highlights"]) > 0

        # Boolean AND + exclusion
        bool_r = client.get("/api/v1/search?q=inverted AND index -java&algorithm=tfidf")
        assert bool_r.status_code == 200
        assert bool_r.json()["total_hits"] == 1
        assert bool_r.json()["hits"][0]["title"] == "State of the Art IR"

        # Metadata filter
        meta_filter = json.dumps({"category": "art"})
        filt_r = client.get(f"/api/v1/search?q=state&metadata={meta_filter}")
        assert filt_r.status_code == 200
        assert filt_r.json()["total_hits"] == 1
        assert filt_r.json()["hits"][0]["title"] == "State Art Museum"

        # Invalid query syntax -> 400
        bad_r = client.get('/api/v1/search?q="unclosed')
        assert bad_r.status_code == 400

        # Suggest, stats, analytics, health
        sug_r = client.get("/api/v1/suggest?prefix=inv")
        assert sug_r.status_code == 200
        assert "inverted" in sug_r.json()["suggestions"]

        stats_r = client.get("/api/v1/stats")
        assert stats_r.status_code == 200
        assert stats_r.json()["total_docs"] == 3

        analytics_r = client.get("/api/v1/analytics")
        assert analytics_r.status_code == 200
        assert analytics_r.json()["total_searches"] >= 3

        health_r = client.get("/api/v1/health")
        assert health_r.status_code == 200
        assert health_r.json()["status"] == "ok"
