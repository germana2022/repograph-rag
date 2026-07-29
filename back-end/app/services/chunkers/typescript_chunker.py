"""TypeScript/TSX/JavaScript/JSX chunker using regex heuristics."""

import re
from pathlib import PurePosixPath

from app.models import CodeChunk
from app.services.chunkers.generic_chunker import chunk_file as generic_chunk


def _is_test_file(file_path: str) -> bool:
    low = file_path.lower()
    if any(d in low for d in ["/tests/", "/test/", "/__tests__/"]):
        return True
    name = PurePosixPath(low).name
    return any(name.startswith(p) for p in ["test.", "spec."]) or any(
        name.endswith(p) for p in [".test.ts", ".test.tsx", ".test.js", ".test.jsx",
                                    ".spec.ts", ".spec.tsx", ".spec.js", ".spec.jsx"]
    )


def _get_language(ext: str) -> str:
    return {"ts": "typescript", "tsx": "tsx", "js": "javascript", "jsx": "jsx", "mjs": "javascript", "cjs": "javascript"}.get(ext, "typescript")


def _find_closing_brace(lines: list[str], start: int, open_char: str = "{", close_char: str = "}") -> int:
    depth = 0
    for i in range(start, len(lines)):
        depth += lines[i].count(open_char) - lines[i].count(close_char)
        if depth <= 0:
            return i + 1
    return len(lines)


def _find_node_end(lines: list[str], start: int) -> int:
    """Find the end of a top-level declaration."""
    for i in range(start, len(lines)):
        stripped = lines[i].strip()
        if stripped == "":
            continue
        if stripped.startswith("export ") or stripped.startswith("function ") or \
           stripped.startswith("async function ") or stripped.startswith("const ") or \
           stripped.startswith("class ") or stripped.startswith("interface ") or \
           stripped.startswith("type ") or stripped.startswith("enum ") or \
           stripped.startswith("import ") or stripped.startswith("}"):
            return i
    return len(lines)


def _extract_name_from_declaration(line: str) -> str | None:
    patterns = [
        r"(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+(?:\*\s+)?(\w+)",
        r"(?:export\s+)?(?:default\s+)?const\s+(\w+)\s*(?:[:=])",
        r"(?:export\s+)?(?:default\s+)?let\s+(\w+)\s*(?:[:=])",
        r"(?:export\s+)?(?:default\s+)?var\s+(\w+)\s*(?:[:=])",
        r"(?:export\s+)?(?:default\s+)?class\s+(\w+)",
        r"(?:export\s+)?(?:default\s+)?interface\s+(\w+)",
        r"(?:export\s+)?(?:default\s+)?type\s+(\w+)",
        r"(?:export\s+)?(?:default\s+)?enum\s+(\w+)",
    ]
    for pat in patterns:
        m = re.search(pat, line)
        if m:
            return m.group(1)
    return None


def _detect_symbol_type(line: str, name: str, file_path: str, lines: list[str], line_idx: int) -> tuple[str, dict]:
    meta: dict = {}
    low_path = file_path.lower()

    # Next.js route handler
    if name in ("GET", "POST", "PUT", "PATCH", "DELETE") and ("/route." in low_path or "\\route." in low_path):
        return "nextjs_route_handler", {"http_method": name}

    # Test
    if _is_test_file(file_path):
        if name.startswith("test") or name.startswith("it") or name.startswith("describe"):
            return "test_case", {}
        if "test" in low_path:
            return "test_function", {}

    # React component (PascalCase function in components/)
    if name[0].isupper():
        if "/components/" in low_path or "\\components\\" in low_path:
            if "/page." in low_path or "\\page." in low_path:
                return "page_component", {}
            if "/layout." in low_path or "\\layout." in low_path:
                return "layout_component", {}
            return "react_component", {}

    # Class / interface / type / enum (check BEFORE service layer)
    stripped = line.strip()
    if re.search(r"(?:export\s+)?(?:default\s+)?class\s+" + re.escape(name), stripped):
        return "class", {}
    if re.search(r"(?:export\s+)?(?:default\s+)?interface\s+" + re.escape(name), stripped):
        return "interface", {}
    if re.search(r"(?:export\s+)?(?:default\s+)?type\s+" + re.escape(name), stripped):
        return "type_alias", {}
    if re.search(r"(?:export\s+)?(?:default\s+)?enum\s+" + re.escape(name), stripped):
        return "enum", {}

    # Zod schema
    if name.endswith("Schema") or name.endswith("schema"):
        return "zod_schema", {}

    # Service layer
    if "/services/" in low_path or "\\services\\" in low_path:
        meta["layer"] = "service"
        if "async" in line.lower():
            return "async_function", meta
        return "function", meta

    # Async function
    if "async" in line.lower():
        return "async_function", meta

    return "function", meta


def chunk_file(file_path: str, content: str) -> list[CodeChunk]:
    if not content:
        return []

    ext = PurePosixPath(file_path).suffix.lstrip(".").lower()
    ext = ext.replace("mjs", "js").replace("cjs", "js")
    language = _get_language(ext)
    lines = content.splitlines(keepends=True)
    file_source_type = "test" if _is_test_file(file_path) else "code"

    chunks: list[CodeChunk] = []
    chunk_index = 0
    i = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped or stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
            i += 1
            continue

        # Detect imports
        if stripped.startswith("import ") or stripped.startswith("from "):
            start = i
            while i < len(lines) and (lines[i].strip().startswith("import ") or
                                       lines[i].strip().startswith("from ") or
                                       lines[i].strip().endswith(";") or
                                       lines[i].strip().endswith("}") or
                                       lines[i].strip().endswith('")') or
                                       lines[i].strip().endswith("')")):
                i += 1
                if ";" in lines[i - 1]:
                    break
            chunks.append(CodeChunk(
                file_path=file_path, content="".join(lines[start:i]),
                chunk_index=chunk_index, source_type=file_source_type, language=language,
                symbol_type="imports", start_line=start + 1, end_line=i,
            ))
            chunk_index += 1
            continue

        # Detect top-level declarations
        name = _extract_name_from_declaration(stripped)
        if name:
            start = i
            brace_line = i
            if "{" not in lines[i]:
                i += 1
                while i < len(lines) and "{" not in lines[i] and not lines[i].strip().startswith("=>"):
                    i += 1
                brace_line = i
            if brace_line < len(lines):
                end = _find_closing_brace(lines, brace_line)
            else:
                end = len(lines)

            symbol_type, meta = _detect_symbol_type(stripped, name, file_path, lines, start)
            chunks.append(CodeChunk(
                file_path=file_path, content="".join(lines[start:end]),
                chunk_index=chunk_index, source_type=file_source_type, language=language,
                symbol_name=name, symbol_type=symbol_type,
                start_line=start + 1, end_line=end, metadata=meta,
            ))
            chunk_index += 1
            i = end
            continue

        i += 1

    if not chunks:
        return generic_chunk(file_path, content)

    return chunks
