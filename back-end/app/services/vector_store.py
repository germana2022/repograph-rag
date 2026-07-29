from typing import Any
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, MatchValue, PointStruct, VectorParams

from app.config import get_settings
from app.services.embedding_service import EmbeddingService


def _result_from_payload(payload: dict[str, Any], score: float = 0.0) -> dict[str, Any]:
    return {
        "score": score,
        "reranked_score": score,
        "match_reason": "semantic_match",
        "path": str(payload.get("path", "")),
        "chunk_id": str(payload.get("chunk_id", "")),
        "chunk_index": int(payload.get("chunk_index", 0)),
        "content": str(payload.get("content", "")),
        "source_type": str(payload.get("source_type", "unknown")),
        "language": str(payload.get("language") or ""),
        "symbol_name": str(payload.get("symbol_name") or "") or None,
        "symbol_type": str(payload.get("symbol_type") or "") or None,
        "start_line": payload.get("start_line"),
        "end_line": payload.get("end_line"),
        "metadata": payload,
    }


class VectorStoreService:
    """Qdrant wrapper for storing and searching code chunks."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.client = QdrantClient(url=self.settings.qdrant_url)
        self.embedding_service = EmbeddingService()
        self.ensure_collection()

    def ensure_collection(self) -> None:
        collections = self.client.get_collections().collections
        exists = any(c.name == self.settings.qdrant_collection for c in collections)
        if not exists:
            self.client.create_collection(
                collection_name=self.settings.qdrant_collection,
                vectors_config=VectorParams(
                    size=self.settings.embedding_dimension,
                    distance=Distance.COSINE,
                ),
            )

    def upsert_chunks(self, chunks: list[dict[str, Any]]) -> int:
        if not chunks:
            return 0
        texts = [chunk["content"] for chunk in chunks]
        vectors = self.embedding_service.embed_documents(texts)
        points = []
        for idx, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
            meta = chunk.get("metadata", {})
            payload = {
                "chunk_id": chunk["id"],
                "content": chunk["content"],
                "path": meta.get("file_path", meta.get("path", "")),
                "analysis_id": meta.get("analysis_id", ""),
                "chunk_index": meta.get("chunk_index", 0),
                "source_type": meta.get("source_type", "unknown"),
                "language": meta.get("language"),
                "symbol_name": meta.get("symbol_name"),
                "symbol_type": meta.get("symbol_type"),
                "start_line": meta.get("start_line"),
                "end_line": meta.get("end_line"),
                "repo_url": meta.get("repo_url", ""),
                "repo_name": meta.get("repo_name", ""),
            }
            if "content_preview" in meta:
                payload["content_preview"] = meta["content_preview"]
            points.append(
                PointStruct(
                    id=abs(hash(chunk["id"])) % (10**18),
                    vector=vector,
                    payload=payload,
                )
            )
        self.client.upsert(collection_name=self.settings.qdrant_collection, points=points)
        return len(points)

    def search(self, query: str, limit: int = 5, analysis_id: str | None = None) -> list[dict[str, Any]]:
        vector = self.embedding_service.embed_query(query)
        query_filter = None
        if analysis_id:
            query_filter = Filter(
                must=[FieldCondition(key="analysis_id", match=MatchValue(value=analysis_id))]
            )
        results = self.client.search(
            collection_name=self.settings.qdrant_collection,
            query_vector=vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        )
        output = []
        for item in results:
            payload = item.payload or {}
            output.append(_result_from_payload(payload, item.score))
        return output

    def find_chunks_by_symbol_names(
        self,
        analysis_id: str,
        symbol_names: list[str],
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Find chunks whose ``symbol_name`` exactly matches any of the given candidates.

        Filters by ``analysis_id`` and returns up to ``limit`` results.
        Compatible with chunks that have no ``symbol_name`` (returns empty for those).
        """
        if not symbol_names or not analysis_id:
            return []

        query_filter = Filter(
            must=[
                FieldCondition(key="analysis_id", match=MatchValue(value=analysis_id)),
            ]
        )
        scroll_limit = min(limit * 5, 500)
        results = self.client.scroll(
            collection_name=self.settings.qdrant_collection,
            scroll_filter=query_filter,
            limit=scroll_limit,
            with_payload=True,
        )[0]

        found: list[dict[str, Any]] = []
        seen_ids: set[str] = set()

        for item in results:
            payload = item.payload or {}
            sn = str(payload.get("symbol_name") or "") or None
            if sn is None:
                continue
            sn_lower = sn.lower()
            for cand in symbol_names:
                cand_lower = cand.lower()
                if sn_lower == cand_lower:
                    chunk_id = str(payload.get("chunk_id", ""))
                    if chunk_id not in seen_ids:
                        seen_ids.add(chunk_id)
                        found.append(_result_from_payload(payload, score=0.95))
                        break

        return found[:limit]

    def list_chunks_by_analysis(
        self, analysis_id: str, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        query_filter = Filter(
            must=[FieldCondition(key="analysis_id", match=MatchValue(value=analysis_id))]
        )
        results = self.client.scroll(
            collection_name=self.settings.qdrant_collection,
            scroll_filter=query_filter,
            limit=limit,
            offset=offset,
            with_payload=True,
        )[0]
        output = []
        for item in results:
            payload = item.payload or {}
            output.append(
                {
                    "path": str(payload.get("path", "")),
                    "chunk_id": str(payload.get("chunk_id", "")),
                    "chunk_index": int(payload.get("chunk_index", 0)),
                    "content": str(payload.get("content", "")),
                    "source_type": str(payload.get("source_type", "unknown")),
                    "language": str(payload.get("language") or ""),
                    "symbol_name": str(payload.get("symbol_name") or "") or None,
                    "symbol_type": str(payload.get("symbol_type") or "") or None,
                    "start_line": payload.get("start_line"),
                    "end_line": payload.get("end_line"),
                }
            )
        return output

    def delete_by_analysis(self, analysis_id: str) -> int:
        """Delete all points for a given analysis_id from Qdrant.

        Returns the number of points deleted (approximate).
        """
        from qdrant_client.models import Filter, FieldCondition, MatchValue

        query_filter = Filter(
            must=[FieldCondition(key="analysis_id", match=MatchValue(value=analysis_id))]
        )
        try:
            result = self.client.delete(
                collection_name=self.settings.qdrant_collection,
                points_selector=query_filter,
            )
            return getattr(result, 'status', None) or 0
        except Exception:
            return 0
