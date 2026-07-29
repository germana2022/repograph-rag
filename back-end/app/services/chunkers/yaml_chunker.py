"""YAML chunker: splits .yaml/.yml files by top-level keys."""

import re
from typing import Any

from app.models import CodeChunk
from app.services.chunkers.generic_chunker import chunk_file as generic_chunk


def _find_top_level_keys(content: str) -> list[tuple[str, int, int]]:
    """Find top-level YAML keys and their line ranges.

    A top-level key is a line that matches ``key:`` at column 0
    (no leading whitespace) and is not inside a quoted block.
    """
    lines = content.splitlines()
    keys: list[tuple[str, int, int]] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        match = re.match(r"^(\w[\w_]*):\s*(.*)$", line)
        if match and not line.startswith(" ") and not line.startswith("\t"):
            key = match.group(1)
            start = i + 1
            j = i + 1
            while j < len(lines):
                if lines[j].strip() == "":
                    j += 1
                    continue
                if not lines[j].startswith(" ") and not lines[j].startswith("\t"):
                    break
                j += 1
            keys.append((key, start, j))
            i = j
        else:
            i += 1
    return keys


def chunk_file(file_path: str, content: str) -> list[CodeChunk]:
    """Chunk a YAML file by top-level keys.

    Falls back to generic chunking if YAML parsing or key detection fails.
    """
    if not content:
        return []

    keys = _find_top_level_keys(content)
    if not keys:
        return generic_chunk(file_path, content)

    lines = content.splitlines(keepends=True)
    chunks: list[CodeChunk] = []
    chunk_index = 0

    for key_name, start, end in keys:
        section_content = "".join(lines[start - 1:end])

        symbol_type = "yaml_section"
        if key_name in ("paths", "components", "info", "servers"):
            symbol_type = "openapi_section"

        chunks.append(
            CodeChunk(
                file_path=file_path,
                content=section_content,
                chunk_index=chunk_index,
                source_type="config",
                language="yaml",
                symbol_name=key_name,
                symbol_type=symbol_type,
                start_line=start,
                end_line=end,
            )
        )
        chunk_index += 1

    return chunks
