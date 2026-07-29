"""Shared Pydantic models for code chunks and related data."""

from typing import Any

from pydantic import BaseModel, Field


class CodeChunk(BaseModel):
    """Represents a single chunk of code after smart chunking."""

    chunk_id: str | None = None
    analysis_id: str | None = None
    file_path: str = ""
    content: str = ""
    chunk_index: int = 0
    source_type: str = "unknown"
    language: str | None = None
    symbol_name: str | None = None
    symbol_type: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    def to_ingest_dict(self) -> dict[str, Any]:
        """Convert to the dict format expected by the ingestion pipeline."""
        meta = {
            "analysis_id": self.analysis_id,
            "file_path": self.file_path,
            "chunk_index": self.chunk_index,
            "source_type": self.source_type,
            "language": self.language,
            "symbol_name": self.symbol_name,
            "symbol_type": self.symbol_type,
            "start_line": self.start_line,
            "end_line": self.end_line,
        }
        meta.update(self.metadata)
        return {
            "id": self.chunk_id,
            "content": self.content,
            "metadata": meta,
        }
