"""Generic chunker: splits any text by max size with line-aware overlap."""

from app.config import get_settings
from app.models import CodeChunk


def chunk_file(file_path: str, content: str) -> list[CodeChunk]:
    """Split content by max_chunk_chars with overlap.

    Respects line boundaries when possible.
    """
    if not content:
        return []

    settings = get_settings()
    max_chars = settings.max_chunk_chars
    overlap = settings.chunk_overlap_chars

    lines = content.splitlines(keepends=True)
    chunks: list[CodeChunk] = []
    start = 0
    chunk_index = 0

    while start < len(lines):
        current_line = start
        char_count = 0
        while current_line < len(lines) and char_count + len(lines[current_line]) <= max_chars:
            char_count += len(lines[current_line])
            current_line += 1

        if current_line == start:
            current_line = start + 1

        chunk_content = "".join(lines[start:current_line])
        chunks.append(
            CodeChunk(
                file_path=file_path,
                content=chunk_content,
                chunk_index=chunk_index,
                source_type="unknown",
                language=None,
                symbol_type="generic",
                start_line=start + 1,
                end_line=current_line,
            )
        )
        chunk_index += 1

        overlap_chars = 0
        overlap_start = current_line - 1
        while overlap_start > start and overlap_chars < overlap:
            overlap_start -= 1
            overlap_chars += len(lines[overlap_start])
        start = overlap_start if overlap_start > start else current_line

        if start >= len(lines):
            break

    return chunks
