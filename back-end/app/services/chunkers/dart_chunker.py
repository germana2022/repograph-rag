"""Dart / Flutter chunker using regex heuristics."""

import re
from pathlib import PurePosixPath

from app.models import CodeChunk
from app.services.chunkers.generic_chunker import chunk_file as generic_chunk


def _is_test_file(file_path: str) -> bool:
    low = file_path.lower()
    name = PurePosixPath(low).name
    return "/test/" in low or "\\test\\" in low or name.startswith("test_") or name.endswith("_test.dart")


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

        # imports
        if stripped.startswith("import ") or stripped.startswith("part ") or stripped.startswith("export "):
            start = i
            while i < len(lines) and (lines[i].strip().startswith("import ") or
                                       lines[i].strip().startswith("part ") or
                                       lines[i].strip().startswith("export ")):
                i += 1
            chunks.append(CodeChunk(
                file_path=file_path, content="".join(lines[start:i]),
                chunk_index=chunk_index, source_type=file_source_type, language="dart",
                symbol_type="imports", start_line=start + 1, end_line=i,
            ))
            chunk_index += 1
            continue

        # Class
        class_match = re.match(
            r"(?:abstract\s+)?(?:class|mixin|extension)\s+(\w+)",
            stripped
        )
        if class_match:
            name = class_match.group(1)
            symbol_type = "class"
            meta = {}

            if "extends" in stripped:
                if "StatelessWidget" in stripped or "StatefulWidget" in stripped:
                    symbol_type = "flutter_widget"
                    meta["framework"] = "flutter"
                    meta["widget_type"] = "stateless" if "StatelessWidget" in stripped else "stateful"
                elif "State<" in stripped or "ChangeNotifier" in stripped:
                    symbol_type = "flutter_state"
                    meta["framework"] = "flutter"
                elif "Consumer" in stripped or "Notify" in stripped:
                    symbol_type = "flutter_provider"

            start = i
            i += 1
            while i < len(lines) and "{" not in lines[i]:
                i += 1
            end = _find_closing_brace(lines, i) if i < len(lines) else len(lines)
            chunks.append(CodeChunk(
                file_path=file_path, content="".join(lines[start:end]),
                chunk_index=chunk_index, source_type=file_source_type, language="dart",
                symbol_name=name, symbol_type=symbol_type,
                start_line=start + 1, end_line=end, metadata=meta,
            ))
            chunk_index += 1
            i = end
            continue

        # Top-level function
        fn_match = re.match(
            r"(?:Future\s*<[^>]+>\s*|void\s+|(\w+(?:<[^>]+>)?)\s+)?(\w+)\s*\([^)]*\)",
            stripped
        )
        if fn_match and not stripped.startswith("import") and not stripped.startswith("part"):
            name = fn_match.group(2) or fn_match.group(1)
            if name and name not in ("if", "for", "while", "switch", "catch", "return", "assert"):
                symbol_type = "function"
                if name.startswith("test") or name.startswith("testWidgets"):
                    symbol_type = "test_function"
                    file_source_type = "test"

                start = i
                i += 1
                while i < len(lines) and "{" not in lines[i]:
                    i += 1
                end = _find_closing_brace(lines, i) if i < len(lines) else i + 1
                chunks.append(CodeChunk(
                    file_path=file_path, content="".join(lines[start:end]),
                    chunk_index=chunk_index, source_type=file_source_type, language="dart",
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
