"""JSON chunker: splits .json files by top-level keys."""

import json
from typing import Any

from app.models import CodeChunk
from app.services.chunkers.generic_chunker import chunk_file as generic_chunk


PRIORITY_KEYS = ["scripts", "dependencies", "devDependencies", "peerDependencies", "config", "compilerOptions"]


def _find_key_line(content: str, key: str) -> int | None:
    """Find the 1-based line number where a top-level JSON key first appears."""
    search = f'"{key}":'
    idx = content.find(search)
    if idx == -1:
        search2 = f"'{key}':"
        idx = content.find(search2)
    if idx == -1:
        return None
    return content[:idx].count("\n") + 1


def chunk_file(file_path: str, content: str) -> list[CodeChunk]:
    """Chunk a JSON file by top-level keys.

    For package.json, prioritizes scripts, dependencies, devDependencies.
    Falls back to generic chunking if JSON parsing fails.
    """
    if not content:
        return []

    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return generic_chunk(file_path, content)

    if not isinstance(data, dict):
        return generic_chunk(file_path, content)

    lines = content.splitlines(keepends=True)
    chunks: list[CodeChunk] = []
    chunk_index = 0

    all_keys = sorted(data.keys())
    priority_keys = [k for k in PRIORITY_KEYS if k in all_keys]
    other_keys = [k for k in all_keys if k not in PRIORITY_KEYS]
    ordered_keys = priority_keys + other_keys

    for key in ordered_keys:
        value = data[key]
        key_line = _find_key_line(content, key)
        if key_line is None:
            continue

        start_line = key_line
        end_line = start_line

        for i in range(start_line, len(lines) + 1):
            end_line = i

        content_str = json.dumps({key: value}, indent=2, ensure_ascii=False)

        chunks.append(
            CodeChunk(
                file_path=file_path,
                content=content_str,
                chunk_index=chunk_index,
                source_type="config",
                language="json",
                symbol_name=key,
                symbol_type="json_section",
                start_line=start_line,
                end_line=end_line,
            )
        )
        chunk_index += 1

    return chunks
