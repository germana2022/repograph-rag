"""Tests for VectorStoreService using mocks."""

from unittest.mock import MagicMock, patch

import pytest

from app.services.vector_store import VectorStoreService


@pytest.fixture
def mock_service() -> VectorStoreService:
    with (
        patch("app.services.vector_store.QdrantClient") as mock_qdrant,
        patch("app.services.vector_store.EmbeddingService") as mock_embed,
    ):
        mock_client = MagicMock()
        mock_qdrant.return_value = mock_client

        mock_embed_instance = MagicMock()
        mock_embed.return_value = mock_embed_instance
        mock_embed_instance.embed_documents.return_value = [[0.1] * 384]
        mock_embed_instance.embed_query.return_value = [0.1] * 384

        mock_client.get_collections.return_value = MagicMock(collections=[])

        service = VectorStoreService()
        return service


class TestVectorStoreService:
    def test_list_chunks_by_analysis(self, mock_service: VectorStoreService) -> None:
        mock_client = mock_service.client
        mock_client.scroll.return_value = (
            [
                MagicMock(
                    payload={
                        "chunk_id": "abc:main.py:0",
                        "content": "print('hello')",
                        "path": "src/main.py",
                        "chunk_index": 0,
                    }
                ),
            ],
            None,
        )

        result = mock_service.list_chunks_by_analysis(
            analysis_id="abc123", limit=10, offset=0
        )
        assert len(result) == 1
        assert result[0]["chunk_id"] == "abc:main.py:0"
        assert result[0]["path"] == "src/main.py"
        assert result[0]["chunk_index"] == 0

    def test_list_chunks_empty(self, mock_service: VectorStoreService) -> None:
        mock_service.client.scroll.return_value = ([], None)
        result = mock_service.list_chunks_by_analysis(
            analysis_id="nonexistent", limit=100
        )
        assert result == []

    def test_search_returns_rich_results(self, mock_service: VectorStoreService) -> None:
        mock_client = mock_service.client
        mock_client.search.return_value = [
            MagicMock(
                score=0.85,
                payload={
                    "chunk_id": "abc:main.py:0",
                    "content": "print('hello')",
                    "path": "src/main.py",
                    "analysis_id": "abc123",
                    "repo_url": "https://github.com/owner/repo",
                    "repo_name": "repo",
                    "chunk_index": 0,
                },
            ),
        ]

        results = mock_service.search(query="test", limit=5)
        assert len(results) == 1
        assert results[0]["score"] == 0.85
        assert results[0]["path"] == "src/main.py"
        assert results[0]["reranked_score"] == 0.85
        assert results[0]["chunk_index"] == 0
        assert results[0]["source_type"] == "unknown"
        assert results[0].get("language") is not None
        assert results[0].get("symbol_name") is None or results[0]["symbol_name"] == ""

    def test_search_filters_by_analysis_id(self, mock_service: VectorStoreService) -> None:
        mock_service.client.search.return_value = []
        results = mock_service.search(query="test", limit=5, analysis_id="abc123")
        assert results == []

    def test_upsert_chunks(self, mock_service: VectorStoreService) -> None:
        chunks = [
            {
                "id": "abc:main.py:0",
                "content": "print('hello')",
                "metadata": {
                    "analysis_id": "abc123",
                    "repo_url": "https://github.com/owner/repo",
                    "repo_name": "repo",
                    "path": "src/main.py",
                    "chunk_index": 0,
                },
            }
        ]
        count = mock_service.upsert_chunks(chunks)
        assert count == 1

    def test_find_chunks_by_symbol_names_found(self, mock_service: VectorStoreService) -> None:
        mock_service.client.scroll.return_value = (
            [
                MagicMock(payload={
                    "chunk_id": "abc:roman.py:1",
                    "content": "def to_roman(): pass",
                    "path": "src/roman.py",
                    "symbol_name": "to_roman",
                    "analysis_id": "abc123",
                    "chunk_index": 1,
                }),
                MagicMock(payload={
                    "chunk_id": "abc:roman.py:2",
                    "content": "def from_roman(): pass",
                    "path": "src/roman.py",
                    "symbol_name": "from_roman",
                    "analysis_id": "abc123",
                    "chunk_index": 2,
                }),
            ],
            None,
        )
        result = mock_service.find_chunks_by_symbol_names(
            analysis_id="abc123",
            symbol_names=["to_roman"],
        )
        assert len(result) == 1
        assert result[0]["symbol_name"] == "to_roman"
        assert result[0]["chunk_id"] == "abc:roman.py:1"

    def test_find_chunks_by_symbol_names_empty_candidates(self, mock_service: VectorStoreService) -> None:
        result = mock_service.find_chunks_by_symbol_names(
            analysis_id="abc123", symbol_names=[]
        )
        assert result == []

    def test_find_chunks_by_symbol_names_no_match(self, mock_service: VectorStoreService) -> None:
        mock_service.client.scroll.return_value = (
            [
                MagicMock(payload={
                    "chunk_id": "abc:roman.py:1",
                    "path": "src/roman.py",
                    "symbol_name": "to_roman",
                    "analysis_id": "abc123",
                }),
            ],
            None,
        )
        result = mock_service.find_chunks_by_symbol_names(
            analysis_id="abc123",
            symbol_names=["nonexistent_symbol"],
        )
        assert result == []

    def test_find_chunks_skips_null_symbol(self, mock_service: VectorStoreService) -> None:
        mock_service.client.scroll.return_value = (
            [
                MagicMock(payload={
                    "chunk_id": "abc:main.py:0",
                    "path": "src/main.py",
                    "symbol_name": None,
                    "analysis_id": "abc123",
                }),
            ],
            None,
        )
        result = mock_service.find_chunks_by_symbol_names(
            analysis_id="abc123",
            symbol_names=["to_roman"],
        )
        assert result == []
