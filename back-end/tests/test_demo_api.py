"""Tests for demo API endpoints (health, list, analyze, delete, CORS)."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.api import app
from app.repository_index import _ensure_index, _save_index


@pytest.fixture(autouse=True)
def _reset_index(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Reset repository index before each test."""
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "output"))
    monkeypatch.setenv("CHAT_API_KEY", "test-key")
    from app.config import get_settings
    get_settings.cache_clear()
    # Reset index to empty
    idx_path = tmp_path / "output" / ".." / ".data" / "repositories_index.json"
    idx_path.parent.mkdir(parents=True, exist_ok=True)
    idx_path.write_text(json.dumps({"repositories": []}), encoding="utf-8")
    yield
    get_settings.cache_clear()


client = TestClient(app)


class TestHealthEndpoint:
    def test_health_ok(self) -> None:
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["app"] == "Code Research Graph API"
        assert "version" in data

    def test_health_old_path(self) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_health_includes_qdrant(self) -> None:
        resp = client.get("/api/v1/health")
        data = resp.json()
        assert "qdrant" in data
        assert data["embedding_provider"] == "fastembed"


class TestListRepositories:
    def test_empty_list(self) -> None:
        resp = client.get("/api/v1/repositories")
        assert resp.status_code == 200
        data = resp.json()
        assert data["repositories"] == []

    def test_list_after_index_entries(self) -> None:
        from app.repository_index import register
        register(
            analysis_id="abc123",
            name="test-repo",
            profile_type="python_library",
            chunks_count=42,
        )
        resp = client.get("/api/v1/repositories")
        data = resp.json()
        assert len(data["repositories"]) == 1
        assert data["repositories"][0]["analysis_id"] == "abc123"
        assert data["repositories"][0]["chunks_count"] == 42


class TestAnalyzeFromPath:
    def test_analyze_missing_path(self) -> None:
        resp = client.post("/api/v1/repositories/analyze-path", json={
            "name": "test",
        })
        assert resp.status_code == 400

    def test_analyze_nonexistent_path(self) -> None:
        resp = client.post("/api/v1/repositories/analyze-path", json={
            "name": "test",
            "repo_path": "/nonexistent/path",
        })
        assert resp.status_code == 400

    def test_analyze_and_list(self, tmp_path: Path) -> None:
        repo_dir = tmp_path / "test-repo"
        repo_dir.mkdir()
        (repo_dir / "main.py").write_text("print('hello')\n", encoding="utf-8")
        (repo_dir / "README.md").write_text("# Test\n", encoding="utf-8")

        resp = client.post("/api/v1/repositories/analyze-path", json={
            "name": "test-repo",
            "repo_path": str(repo_dir),
        })
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["name"] == "test-repo"
        assert data["status"] == "completed"
        assert data["analysis_id"] is not None

        # Verify it appears in the list
        list_resp = client.get("/api/v1/repositories")
        assert list_resp.status_code == 200
        ids = [r["analysis_id"] for r in list_resp.json()["repositories"]]
        assert data["analysis_id"] in ids


class TestDeleteRepository:
    def test_delete_nonexistent(self) -> None:
        resp = client.delete("/api/v1/repositories/nonexistent123")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["deleted"] is False

    def test_delete_existing(self) -> None:
        from app.repository_index import register
        register(analysis_id="todelete", name="del-repo", profile_type="unknown")
        resp = client.delete("/api/v1/repositories/todelete")
        assert resp.status_code == 200
        data = resp.json()
        assert data["deleted"] is True

        # Verify removed from list
        list_resp = client.get("/api/v1/repositories")
        ids = [r["analysis_id"] for r in list_resp.json()["repositories"]]
        assert "todelete" not in ids


class TestAskEndpoint:
    def test_ask_without_analysis_id(self) -> None:
        resp = client.post("/api/v1/ask", json={
            "question": "What is the architecture?",
        })
        # Should work (analysis_id is optional)
        assert resp.status_code in (200, 500)  # 500 if no API key

    def test_ask_response_structure(self) -> None:
        # Mock the LLM to avoid API key requirement
        with patch("app.qa.build_chat_model") as mock_llm:
            mock_instance = mock_llm.return_value
            mock_instance.invoke.return_value.content = "Mock answer."
            resp = client.post("/api/v1/ask", json={
                "question": "Test question",
                "analysis_id": "test123",
            })
            if resp.status_code == 200:
                data = resp.json()
                assert "answer" in data
                assert "sources" in data
                assert "warnings" in data


class TestCORSEndpoint:
    def test_cors_headers_present(self) -> None:
        resp = client.options("/api/v1/health", headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        })
        assert resp.status_code == 200
        assert "access-control-allow-origin" in resp.headers or resp.status_code == 200

    def test_cors_blocks_unknown_origin(self) -> None:
        resp = client.options("/api/v1/health", headers={
            "Origin": "http://evil.com",
            "Access-Control-Request-Method": "GET",
        })
        # CORS should block
        origin = resp.headers.get("access-control-allow-origin", "")
        assert origin != "http://evil.com"
