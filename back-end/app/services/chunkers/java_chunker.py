"""Java chunker using regex heuristics."""

import re
from pathlib import PurePosixPath

from app.models import CodeChunk
from app.services.chunkers.generic_chunker import chunk_file as generic_chunk


def _is_test_file(file_path: str) -> bool:
    low = file_path.lower()
    name = PurePosixPath(low).name
    return "/test/" in low or "\\test\\" in low or name.startswith("test") or name.endswith("test.java")


def _find_closing_brace(lines: list[str], start: int) -> int:
    depth = 0
    for i in range(start, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        if depth <= 0:
            return i + 1
    return len(lines)


def _find_spring_http_method(lines: list[str], idx: int) -> str | None:
    for j in range(max(0, idx - 5), idx):
        prev = lines[j].strip()
        for ann in ["GetMapping", "PostMapping", "PutMapping", "PatchMapping", "DeleteMapping"]:
            if ann in prev:
                return ann.replace("Mapping", "").upper()
    return None


def _spring_http_method(lines: list[str], idx: int) -> str | None:
    """Find the closest mapping annotation above idx (scanning backwards)."""
    for j in range(idx - 1, max(-1, idx - 6), -1):
        if j < 0:
            break
        prev = lines[j].strip()
        for ann in ["GetMapping", "PostMapping", "PutMapping", "PatchMapping", "DeleteMapping"]:
            if ann in prev:
                return ann.replace("Mapping", "").upper()
    return None


def chunk_file(file_path: str, content: str) -> list[CodeChunk]:
    if not content:
        return []

    lines = content.splitlines(keepends=True)
    file_source_type = "test" if _is_test_file(file_path) else "code"
    chunks: list[CodeChunk] = []
    chunk_index = 0
    i = 0

    def _try_method(idx: int) -> tuple[CodeChunk | None, int]:
        stripped = lines[idx].strip()
        method_match = re.match(
            r"(?:public|private|protected|static|\s)*(?:<[^>]+>\s*)?(\w+(?:<[^>]+>)?)\s+(\w+)\s*\([^)]*\)",
            stripped
        )
        if not method_match:
            return None, idx
        if stripped.startswith("import") or stripped.startswith("package"):
            return None, idx
        return_type = method_match.group(1)
        method_name = method_match.group(2)
        if return_type.lower() in ("if", "for", "while", "foreach", "switch", "catch", "return"):
            return None, idx

        symbol_type = "method"
        meta: dict = {}

        http_method = _spring_http_method(lines, idx)
        if http_method:
            symbol_type = "spring_endpoint"
            meta["http_method"] = http_method
            meta["framework"] = "spring"

        if method_name.startswith("test") or _is_test_file(file_path):
            symbol_type = "test_method"

        start = idx
        brace_line = idx
        if "{" not in lines[idx]:
            j = idx + 1
            while j < len(lines) and "{" not in lines[j]:
                j += 1
            brace_line = j
        end = _find_closing_brace(lines, brace_line) if brace_line < len(lines) else len(lines)
        chunk = CodeChunk(
            file_path=file_path, content="".join(lines[start:end]),
            chunk_index=chunk_index, source_type=file_source_type, language="java",
            symbol_name=method_name, symbol_type=symbol_type,
            start_line=start + 1, end_line=end, metadata=meta,
        )
        return chunk, end

    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue

        if stripped.startswith("package ") and stripped.endswith(";"):
            chunks.append(CodeChunk(
                file_path=file_path, content=stripped,
                chunk_index=chunk_index, source_type=file_source_type, language="java",
                symbol_type="package", start_line=i + 1, end_line=i + 1,
            ))
            chunk_index += 1
            i += 1
            continue

        if stripped.startswith("import ") and stripped.endswith(";"):
            start = i
            while i < len(lines) and lines[i].strip().startswith("import "):
                i += 1
            chunks.append(CodeChunk(
                file_path=file_path, content="".join(lines[start:i]),
                chunk_index=chunk_index, source_type=file_source_type, language="java",
                symbol_type="imports", start_line=start + 1, end_line=i,
            ))
            chunk_index += 1
            continue

        class_match = re.match(
            r"(?:public|private|protected|static|abstract|\s)*(?:class|interface|enum)\s+(\w+)",
            stripped
        )
        if class_match:
            name = class_match.group(1)
            symbol_type = "class"
            if "interface" in stripped:
                symbol_type = "interface"
            elif "enum" in stripped:
                symbol_type = "enum"
            meta = {}
            if name.endswith("Controller"):
                symbol_type = "spring_controller"
                meta["framework"] = "spring"
            elif name.endswith("Service"):
                symbol_type = "spring_service"
                meta["framework"] = "spring"
            elif name.endswith("Repository") or name.endswith("Repo"):
                symbol_type = "spring_repository"
                meta["framework"] = "spring"

            start = i
            brace_line = i
            if "{" not in lines[i]:
                i += 1
                while i < len(lines) and "{" not in lines[i]:
                    i += 1
                brace_line = i
            class_block_end = _find_closing_brace(lines, brace_line) if brace_line < len(lines) else len(lines)

            chunks.append(CodeChunk(
                file_path=file_path, content="".join(lines[start:class_block_end]),
                chunk_index=chunk_index, source_type=file_source_type, language="java",
                symbol_name=name, symbol_type=symbol_type,
                start_line=start + 1, end_line=class_block_end, metadata=meta,
            ))
            chunk_index += 1
            i = start + 1
            while i < class_block_end:
                ch, new_i = _try_method(i)
                if ch is not None:
                    ch.chunk_index = chunk_index
                    chunks.append(ch)
                    chunk_index += 1
                    i = new_i
                else:
                    i += 1
            i = class_block_end
            continue

        ch, new_i = _try_method(i)
        if ch is not None:
            ch.chunk_index = chunk_index
            chunks.append(ch)
            chunk_index += 1
            i = new_i
            continue

        i += 1

    if not chunks:
        return generic_chunk(file_path, content)
    return chunks
