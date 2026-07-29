"""Go chunker using regex heuristics."""

import re
from pathlib import PurePosixPath

from app.models import CodeChunk
from app.services.chunkers.generic_chunker import chunk_file as generic_chunk


def _is_test_file(file_path: str) -> bool:
    name = PurePosixPath(file_path.lower()).name
    return name.endswith("_test.go")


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

    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue

        # package
        if stripped.startswith("package "):
            pkg_name = stripped.split()[1] if len(stripped.split()) > 1 else "main"
            chunks.append(CodeChunk(
                file_path=file_path, content=stripped,
                chunk_index=chunk_index, source_type=file_source_type, language="go",
                symbol_name=pkg_name, symbol_type="package",
                start_line=i + 1, end_line=i + 1,
            ))
            chunk_index += 1
            i += 1
            continue

        # imports
        if stripped == "import (" or stripped.startswith("import \""):
            start = i
            if stripped.startswith("import \""):
                i += 1
            else:
                i += 1
                while i < len(lines) and not lines[i].strip() == ")":
                    i += 1
                i += 1
            chunks.append(CodeChunk(
                file_path=file_path, content="".join(lines[start:i]),
                chunk_index=chunk_index, source_type=file_source_type, language="go",
                symbol_type="imports", start_line=start + 1, end_line=i,
            ))
            chunk_index += 1
            continue

        # Struct
        if re.match(r"type\s+(\w+)\s+struct", stripped):
            m = re.match(r"type\s+(\w+)\s+struct", stripped)
            name = m.group(1)
            start = i
            brace_line = i
            if "{" not in lines[i]:
                i += 1
                while i < len(lines) and "{" not in lines[i]:
                    i += 1
                brace_line = i
            end = _find_closing_brace(lines, brace_line) if brace_line < len(lines) else len(lines)
            chunks.append(CodeChunk(
                file_path=file_path, content="".join(lines[start:end]),
                chunk_index=chunk_index, source_type=file_source_type, language="go",
                symbol_name=name, symbol_type="struct",
                start_line=start + 1, end_line=end,
            ))
            chunk_index += 1
            i = end
            continue

        # Interface
        if re.match(r"type\s+(\w+)\s+interface", stripped):
            m = re.match(r"type\s+(\w+)\s+interface", stripped)
            name = m.group(1)
            start = i
            brace_line = i
            if "{" not in lines[i]:
                i += 1
                while i < len(lines) and "{" not in lines[i]:
                    i += 1
                brace_line = i
            end = _find_closing_brace(lines, brace_line) if brace_line < len(lines) else len(lines)
            chunks.append(CodeChunk(
                file_path=file_path, content="".join(lines[start:end]),
                chunk_index=chunk_index, source_type=file_source_type, language="go",
                symbol_name=name, symbol_type="interface",
                start_line=start + 1, end_line=end,
            ))
            chunk_index += 1
            i = end
            continue

        # Type alias
        if re.match(r"type\s+(\w+)\s+=", stripped):
            m = re.match(r"type\s+(\w+)\s+=", stripped)
            name = m.group(1)
            chunks.append(CodeChunk(
                file_path=file_path, content=stripped,
                chunk_index=chunk_index, source_type=file_source_type, language="go",
                symbol_name=name, symbol_type="type_alias",
                start_line=i + 1, end_line=i + 1,
            ))
            chunk_index += 1
            i += 1
            continue

        # Function (including methods with receivers)
        fn_match = re.match(
            r"(?:func\s+)(?:\([^)]*\)\s+)?(\w+)\s*\([^)]*\)(?:\s*\([^)]*\))?(?:\s*\{)?",
            stripped
        )
        if fn_match and stripped.startswith("func "):
            name = fn_match.group(1)
            symbol_type = "function"

            # Test function
            if name.startswith("Test") and _is_test_file(file_path):
                symbol_type = "test_function"
                file_source_type = "test"
            elif name.endswith("Handler") or name.endswith("HandlerFunc"):
                symbol_type = "http_handler"
            else:
                # Check for receiver (func (s *Type) MethodName(...))
                before_parens = stripped.split("func ")[1] if "func " in stripped else ""
                if "(" in before_parens and ")" in before_parens:
                    open_idx = before_parens.index("(")
                    close_idx = before_parens.index(")")
                    receiver = before_parens[open_idx:close_idx + 1]
                    if receiver.strip() != "()":
                        symbol_type = "method"

            start = i
            brace_line = i
            if "{" not in lines[i]:
                i += 1
                while i < len(lines) and "{" not in lines[i]:
                    i += 1
                brace_line = i
            end = _find_closing_brace(lines, brace_line) if brace_line < len(lines) else len(lines)
            chunks.append(CodeChunk(
                file_path=file_path, content="".join(lines[start:end]),
                chunk_index=chunk_index, source_type=file_source_type, language="go",
                symbol_name=name, symbol_type=symbol_type,
                start_line=start + 1, end_line=end,
            ))
            chunk_index += 1
            i = end
            continue

        i += 1

    if not chunks:
        return generic_chunk(file_path, content)
    return chunks
