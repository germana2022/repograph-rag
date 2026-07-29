"""C# chunker using regex heuristics."""

import re
from pathlib import PurePosixPath

from app.models import CodeChunk
from app.services.chunkers.generic_chunker import chunk_file as generic_chunk


def _is_test_file(file_path: str) -> bool:
    low = file_path.lower()
    name = PurePosixPath(low).name
    if "/tests/" in low or "\\tests\\" in low or "/test/" in low:
        return True
    return name.startswith("test") or name.endswith("tests.cs")


def _find_closing_brace(lines: list[str], start: int) -> int:
    depth = 0
    for i in range(start, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        if depth <= 0:
            return i + 1
    return len(lines)


def chunk_file(file_path: str, content: str) -> list[CodeChunk]:
    if not content:
        return []

    lines = content.splitlines(keepends=True)
    file_source_type = "test" if _is_test_file(file_path) else "code"
    chunks: list[CodeChunk] = []
    chunk_index = 0
    i = 0

    # Helper: try to detect method starting at line i. Returns (chunk, new_i) or None.
    def _try_method(idx: int) -> tuple[CodeChunk | None, int]:
        stripped = lines[idx].strip()
        # Check for method signature
        method_match = re.match(
            r"(?:public|private|protected|internal|static|\s)*(?:async\s+)?"
            r"(?:virtual\s+|override\s+|partial\s+)?"
            r"(\w+(?:<[^>]+>)?)\s+(\w+)\s*\([^)]*\)",
            stripped
        )
        if not method_match:
            return None, idx
        return_type = method_match.group(1)
        method_name = method_match.group(2)
        if return_type.lower() in ("if", "for", "while", "foreach", "switch", "using", "catch", "return"):
            return None, idx

        symbol_type = "method"
        is_async = "async" in stripped.lower()
        if is_async:
            symbol_type = "async_method"
        meta: dict = {}
        for j in range(idx - 1, max(-1, idx - 6), -1):
            if j < 0:
                break
            prev = lines[j].strip()
            if prev.startswith("[") and ("HttpGet" in prev or "HttpPost" in prev or
                                          "HttpPut" in prev or "HttpDelete" in prev or
                                          "HttpPatch" in prev):
                http_method = prev.strip("[]").replace("Http", "").upper()
                symbol_type = "action_method"
                meta["http_method"] = http_method
                meta["framework"] = "aspnet_core"
                break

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
            chunk_index=chunk_index, source_type=file_source_type, language="csharp",
            symbol_name=method_name, symbol_type=symbol_type,
            start_line=start + 1, end_line=end, metadata=meta,
        )
        return chunk, end

    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue

        # using statements
        if stripped.startswith("using "):
            start = i
            while i < len(lines) and lines[i].strip().startswith("using "):
                i += 1
            chunks.append(CodeChunk(
                file_path=file_path, content="".join(lines[start:i]),
                chunk_index=chunk_index, source_type=file_source_type, language="csharp",
                symbol_type="imports", start_line=start + 1, end_line=i,
            ))
            chunk_index += 1
            continue

        # Class / Interface / Record / Struct / Enum
        class_match = re.match(
            r"(?:public|private|protected|internal|static|\s)*(?:partial\s+)?"
            r"(?:class|interface|record|struct|enum)\s+(\w+)",
            stripped
        )
        if class_match:
            name = class_match.group(1)
            symbol_type = "class"
            if "interface" in stripped:
                symbol_type = "interface"
            elif "record" in stripped:
                symbol_type = "record"
            elif "struct" in stripped:
                symbol_type = "struct"
            elif "enum" in stripped:
                symbol_type = "enum"
            if "controller" in name.lower():
                symbol_type = "controller"

            meta = {}
            if symbol_type == "controller":
                meta["framework"] = "aspnet_core"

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
                chunk_index=chunk_index, source_type=file_source_type, language="csharp",
                symbol_name=name, symbol_type=symbol_type,
                start_line=start + 1, end_line=class_block_end, metadata=meta,
            ))
            chunk_index += 1
            i = start + 1

            # Scan inside class for methods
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

        # Minimal API endpoints (app.MapGet, etc.)
        minimal_match = re.match(r"app\.(MapGet|MapPost|MapPut|MapDelete|MapPatch)\s*\(\s*\"([^\"]+)\"", stripped)
        if minimal_match:
            http_method = minimal_match.group(1).replace("Map", "").upper()
            route = minimal_match.group(2)
            start = i
            if ";" not in lines[i]:
                i += 1
                while i < len(lines) and ";" not in lines[i]:
                    i += 1
                i += 1
            else:
                i += 1
            chunks.append(CodeChunk(
                file_path=file_path, content="".join(lines[start:i]),
                chunk_index=chunk_index, source_type=file_source_type, language="csharp",
                symbol_name=f"{http_method} {route}", symbol_type="minimal_api_endpoint",
                start_line=start + 1, end_line=i,
                metadata={"http_method": http_method, "route_style": "aspnet_minimal_api", "framework": "aspnet_core"},
            ))
            chunk_index += 1
            continue

        # Try method outside class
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
