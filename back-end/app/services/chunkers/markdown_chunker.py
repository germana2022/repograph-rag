"""Markdown chunker: splits .md files by headings."""

import re

from app.models import CodeChunk
from app.services.chunkers.generic_chunker import chunk_file as generic_chunk


def chunk_file(file_path: str, content: str) -> list[CodeChunk]:
    """Chunk a Markdown file by headings (#, ##, ###).

    Falls back to generic chunking if no headings are found.
    """
    if not content:
        return []

    lines = content.splitlines(keepends=True)
    heading_pattern = re.compile(r"^(#{1,3})\s+(.+)$", re.MULTILINE)
    heading_matches = list(heading_pattern.finditer(content))

    if not heading_matches:
        return generic_chunk(file_path, content)

    chunks: list[CodeChunk] = []
    chunk_index = 0

    for i, match in enumerate(heading_matches):
        heading_level = len(match.group(1))
        section_title = match.group(2).strip()
        start_line = content[:match.start()].count("\n") + 1

        if i + 1 < len(heading_matches):
            end_line = content[:heading_matches[i + 1].start()].count("\n")
        else:
            end_line = len(lines)

        section_content = "".join(lines[start_line - 1:end_line])

        chunks.append(
            CodeChunk(
                file_path=file_path,
                content=section_content,
                chunk_index=chunk_index,
                source_type="doc",
                language="markdown",
                symbol_name=section_title,
                symbol_type="markdown_section",
                start_line=start_line,
                end_line=end_line,
            )
        )
        chunk_index += 1

    return chunks
