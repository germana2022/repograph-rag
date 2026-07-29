"""Central chunking service that dispatches to language-specific chunkers."""

from pathlib import PurePosixPath
from typing import Any

from app.models import CodeChunk
from app.services.source_classifier import classify_source_type

from .chunkers import (
    csharp_chunker, dart_chunker, generic_chunker, go_chunker, java_chunker,
    json_chunker, markdown_chunker, python_chunker, typescript_chunker, yaml_chunker,
)


class ChunkingService:
    """Orchestrates smart code chunking for different file types."""

    def chunk_file(self, file_path: str, content: str) -> list[CodeChunk]:
        """Chunk a single file based on its extension and content type."""
        if not content:
            return []

        ext = PurePosixPath(file_path).suffix.lower()
        lang_map: dict[str, str] = {
            ".ts": "typescript", ".tsx": "tsx", ".js": "javascript", ".jsx": "jsx",
            ".mjs": "javascript", ".cjs": "javascript",
        }

        if ext == ".py":
            chunks = python_chunker.chunk_file(file_path, content)
        elif ext == ".md":
            chunks = markdown_chunker.chunk_file(file_path, content)
        elif ext in {".yaml", ".yml"}:
            chunks = yaml_chunker.chunk_file(file_path, content)
        elif ext == ".json":
            chunks = json_chunker.chunk_file(file_path, content)
        elif ext in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"):
            chunks = typescript_chunker.chunk_file(file_path, content)
        elif ext == ".cs":
            chunks = csharp_chunker.chunk_file(file_path, content)
        elif ext == ".java":
            chunks = java_chunker.chunk_file(file_path, content)
        elif ext == ".dart":
            chunks = dart_chunker.chunk_file(file_path, content)
        elif ext == ".go":
            chunks = go_chunker.chunk_file(file_path, content)
        else:
            chunks = generic_chunker.chunk_file(file_path, content)

        for c in chunks:
            if not c.source_type or c.source_type == "unknown":
                c.source_type = classify_source_type(file_path)

        return chunks

    def chunk_files(
        self,
        extracted_files: dict[str, str],
        analysis_id: str,
        repo_url: str,
        repo_name: str,
    ) -> list[dict[str, Any]]:
        """Chunk multiple files and return ingestion-ready dicts.

        This is the main entry point used by the LangGraph node.
        Returns list of dicts with ``id``, ``content``, and ``metadata``.
        """
        all_chunks: list[dict[str, Any]] = []
        global_index = 0

        for file_path, content in extracted_files.items():
            chunks = self.chunk_file(file_path, content)
            for chunk in chunks:
                chunk.analysis_id = analysis_id
                chunk.file_path = file_path
                chunk.chunk_id = f"{analysis_id}:{file_path}:{chunk.chunk_index}"
                if not chunk.source_type or chunk.source_type == "unknown":
                    chunk.source_type = classify_source_type(file_path)
                if "repo_url" not in chunk.metadata:
                    chunk.metadata["repo_url"] = repo_url
                if "repo_name" not in chunk.metadata:
                    chunk.metadata["repo_name"] = repo_name
                all_chunks.append(chunk.to_ingest_dict())
                global_index += 1

        return all_chunks

    def get_chunking_strategy(self) -> str:
        return "smart_code_chunking"
