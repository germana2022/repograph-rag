"""Python AST-based chunker: splits .py files by logical units."""

import ast
import re
from typing import Any

from app.config import get_settings
from app.models import CodeChunk
from app.services.chunkers.generic_chunker import chunk_file as generic_chunk


FASTAPI_DECORATORS = {"app.get", "app.post", "app.put", "app.delete", "app.patch",
                      "router.get", "router.post", "router.put", "router.delete", "router.patch",
                      "api_route"}


def _get_source_segment(lines: list[str], node: ast.AST) -> str:
    """Extract source lines for a given AST node."""
    if not hasattr(node, "lineno"):
        return ""
    start = node.lineno - 1
    end = node.end_lineno if hasattr(node, "end_lineno") and node.end_lineno else start + 1
    return "".join(lines[start:end])


def _is_fastapi_endpoint(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Check if a function has a FastAPI-like decorator."""
    for dec in node.decorator_list:
        if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
            full = f"{dec.func.value.id}.{dec.func.attr}" if isinstance(dec.func.value, ast.Name) else ""
            if full in FASTAPI_DECORATORS:
                return True
        elif isinstance(dec, ast.Attribute):
            full = f"{dec.value.id}.{dec.attr}" if isinstance(dec.value, ast.Name) else ""
            if full in FASTAPI_DECORATORS:
                return True
    return False


def _get_symbol_name(node: ast.AST) -> str | None:
    """Get a meaningful name from an AST node."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return node.name
    return None


def _chunk_top_level_nodes(
    file_path: str,
    content: str,
    lines: list[str],
    nodes: list[ast.AST],
) -> list[CodeChunk]:
    """Chunk by top-level AST nodes."""
    chunks: list[CodeChunk] = []
    chunk_index = 0
    processed_end = 0

    for node in nodes:
        if not hasattr(node, "lineno"):
            continue

        start_line = node.lineno
        end_line = getattr(node, "end_lineno", start_line) or start_line

        if start_line > processed_end + 1:
            filler = "".join(lines[processed_end:start_line - 1]).strip()
            if filler:
                chunks.append(
                    CodeChunk(
                        file_path=file_path,
                        content=filler,
                        chunk_index=chunk_index,
                        source_type="code",
                        language="python",
                        symbol_type="module",
                        start_line=processed_end + 1,
                        end_line=start_line - 1,
                    )
                )
                chunk_index += 1

        segment = _get_source_segment(lines, node)

        symbol_type: str = "module"
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            symbol_type = "imports"
        elif isinstance(node, ast.ClassDef):
            symbol_type = "class"
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_"):
                symbol_type = "test_function"
            elif _is_fastapi_endpoint(node):
                symbol_type = "fastapi_endpoint"
            else:
                symbol_type = "function"

        symbol_name = _get_symbol_name(node)

        chunks.append(
            CodeChunk(
                file_path=file_path,
                content=segment,
                chunk_index=chunk_index,
                source_type="code",
                language="python",
                symbol_name=symbol_name,
                symbol_type=symbol_type,
                start_line=start_line,
                end_line=end_line,
            )
        )
        chunk_index += 1
        processed_end = end_line

    remaining = "".join(lines[processed_end:]).strip()
    if remaining:
        chunks.append(
            CodeChunk(
                file_path=file_path,
                content=remaining,
                chunk_index=chunk_index,
                source_type="code",
                language="python",
                symbol_type="module",
                start_line=processed_end + 1,
                end_line=len(lines),
            )
        )

    return chunks


def chunk_file(file_path: str, content: str) -> list[CodeChunk]:
    """Chunk a Python file by logical units using AST.

    Falls back to generic chunking if AST parsing fails.
    """
    if not content:
        return []

    lines = content.splitlines(keepends=True)

    try:
        tree = ast.parse(content)
    except SyntaxError:
        return generic_chunk(file_path, content)

    top_level = [n for n in ast.iter_child_nodes(tree) if isinstance(n, (
        ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
        ast.Import, ast.ImportFrom,
    ))]

    if not top_level:
        return generic_chunk(file_path, content)

    return _chunk_top_level_nodes(file_path, content, lines, top_level)
