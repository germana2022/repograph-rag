from app.models import CodeChunk
from app.services.chunkers import generic_chunker, json_chunker, markdown_chunker, python_chunker, yaml_chunker
from app.services.chunking_service import ChunkingService


class TestPythonChunker:
    def test_chunks_functions(self) -> None:
        content = """
import math

CONSTANT = 42

def to_roman(n: int) -> str:
    result = ""
    return result

def from_roman(s: str) -> int:
    return 0
"""
        chunks = python_chunker.chunk_file("roman.py", content)
        symbols = [(c.symbol_name, c.symbol_type) for c in chunks]
        assert ("to_roman", "function") in symbols
        assert ("from_roman", "function") in symbols

    def test_detects_imports(self) -> None:
        content = "import os\nimport sys\n\nx = 1\n"
        chunks = python_chunker.chunk_file("main.py", content)
        types = [c.symbol_type for c in chunks]
        assert "imports" in types

    def test_detects_class(self) -> None:
        content = "class MyClass:\n    pass\n"
        chunks = python_chunker.chunk_file("main.py", content)
        assert any(c.symbol_type == "class" for c in chunks)
        assert any(c.symbol_name == "MyClass" for c in chunks)

    def test_detects_test_function(self) -> None:
        content = "def test_converts_one_to_roman_i():\n    assert True\n"
        chunks = python_chunker.chunk_file("test_roman.py", content)
        assert any(c.symbol_type == "test_function" for c in chunks)

    def test_detects_fastapi_endpoint(self) -> None:
        content = """
from fastapi import FastAPI
app = FastAPI()

@app.get("/users")
def list_users():
    return []
"""
        chunks = python_chunker.chunk_file("main.py", content)
        assert any(c.symbol_type == "fastapi_endpoint" for c in chunks)

    def test_preserves_start_end_line(self) -> None:
        content = "def foo():\n    pass\n"
        chunks = python_chunker.chunk_file("main.py", content)
        foo = next(c for c in chunks if c.symbol_name == "foo")
        assert foo.start_line == 1
        assert foo.end_line == 2

    def test_fallback_on_syntax_error(self) -> None:
        content = "this is not valid python @@@"
        chunks = python_chunker.chunk_file("broken.py", content)
        assert len(chunks) >= 1
        assert chunks[0].symbol_type == "generic"

    def test_no_top_level_nodes_uses_generic(self) -> None:
        content = "x = 1\ny = 2\nz = 3\n"
        chunks = python_chunker.chunk_file("main.py", content)
        assert len(chunks) >= 1


class TestMarkdownChunker:
    def test_chunks_by_headings(self) -> None:
        content = "# Project Setup\n\nInstall dependencies.\n\n## Configuration\n\nSet env vars.\n"
        chunks = markdown_chunker.chunk_file("README.md", content)
        assert len(chunks) >= 2
        assert any(c.symbol_name == "Project Setup" for c in chunks)
        assert any(c.symbol_name == "Configuration" for c in chunks)

    def test_preserves_heading_in_chunk(self) -> None:
        content = "# Title\n\nSome content\n"
        chunks = markdown_chunker.chunk_file("doc.md", content)
        assert chunks[0].content.startswith("# Title")

    def test_fallback_when_no_headings(self) -> None:
        content = "Just a paragraph.\nAnother paragraph.\n"
        chunks = markdown_chunker.chunk_file("doc.md", content)
        assert len(chunks) >= 1
        assert chunks[0].symbol_type == "generic"


class TestYamlChunker:
    def test_chunks_by_top_level_keys(self) -> None:
        content = """
info:
  title: Test
paths:
  /users:
    get:
      summary: List
"""
        chunks = yaml_chunker.chunk_file("openapi.yaml", content)
        symbols = [c.symbol_name for c in chunks]
        assert "info" in symbols
        assert "paths" in symbols

    def test_detects_openapi_section(self) -> None:
        content = "paths:\n  /test:\n    get:\n      summary: x\n"
        chunks = yaml_chunker.chunk_file("openapi.yaml", content)
        paths_chunk = next(c for c in chunks if c.symbol_name == "paths")
        assert paths_chunk.symbol_type == "openapi_section"

    def test_fallback_if_no_keys(self) -> None:
        content = "just a line\n"
        chunks = yaml_chunker.chunk_file("config.yaml", content)
        assert len(chunks) >= 1


class TestJsonChunker:
    def test_chunks_by_top_level_keys(self) -> None:
        content = '{"name": "test", "scripts": {"test": "pytest"}, "dependencies": {"fastapi": "^0.115"}}'
        chunks = json_chunker.chunk_file("package.json", content)
        symbols = [c.symbol_name for c in chunks]
        assert "scripts" in symbols
        assert "dependencies" in symbols
        assert "name" in symbols

    def test_priority_keys_first(self) -> None:
        content = '{"name": "test", "scripts": {"test": "pytest"}, "dependencies": {"fastapi": "^0.115"}}'
        chunks = json_chunker.chunk_file("package.json", content)
        assert chunks[0].symbol_name == "scripts"
        assert chunks[1].symbol_name == "dependencies"

    def test_fallback_on_invalid_json(self) -> None:
        content = "not json"
        chunks = json_chunker.chunk_file("config.json", content)
        assert len(chunks) >= 1
        assert chunks[0].symbol_type == "generic"

    def test_fallback_on_non_dict_json(self) -> None:
        content = "[1, 2, 3]"
        chunks = json_chunker.chunk_file("list.json", content)
        assert len(chunks) >= 1


class TestGenericChunker:
    def test_chunks_by_size(self) -> None:
        content = "line " * 500
        chunks = generic_chunker.chunk_file("file.txt", content)
        assert len(chunks) >= 1
        assert all(c.symbol_type == "generic" for c in chunks)

    def test_tracks_line_numbers(self) -> None:
        content = "a\nb\nc\nd\ne\n"
        chunks = generic_chunker.chunk_file("file.txt", content)
        assert chunks[0].start_line == 1
        assert chunks[0].end_line > 1

    def test_empty_content(self) -> None:
        chunks = generic_chunker.chunk_file("empty.txt", "")
        assert chunks == []


class TestChunkingService:
    def test_dispatches_python(self) -> None:
        service = ChunkingService()
        chunks = service.chunk_file("main.py", "def foo():\n    pass\n")
        assert len(chunks) >= 1
        assert chunks[0].language == "python"

    def test_dispatches_markdown(self) -> None:
        service = ChunkingService()
        chunks = service.chunk_file("README.md", "# Title\n\nBody\n")
        assert len(chunks) >= 1
        assert chunks[0].language == "markdown"

    def test_dispatches_yaml(self) -> None:
        service = ChunkingService()
        chunks = service.chunk_file("config.yaml", "key:\n  sub: value\n")
        assert len(chunks) >= 1

    def test_dispatches_json(self) -> None:
        service = ChunkingService()
        chunks = service.chunk_file("pkg.json", '{"a": 1}')
        assert len(chunks) >= 1

    def test_dispatches_other_to_generic(self) -> None:
        service = ChunkingService()
        chunks = service.chunk_file("file.txt", "hello\nworld\n")
        assert len(chunks) >= 1
        assert chunks[0].symbol_type == "generic"

    def test_chunk_files_returns_ingest_dicts(self) -> None:
        service = ChunkingService()
        result = service.chunk_files(
            extracted_files={"main.py": "def foo():\n    pass\n"},
            analysis_id="abc123",
            repo_url="https://github.com/owner/repo",
            repo_name="repo",
        )
        assert len(result) >= 1
        assert "id" in result[0]
        assert "content" in result[0]
        assert "metadata" in result[0]
        meta = result[0]["metadata"]
        assert meta.get("analysis_id") == "abc123"

    def test_empty_files(self) -> None:
        service = ChunkingService()
        result = service.chunk_files({}, analysis_id="abc", repo_url="", repo_name="")
        assert result == []


class TestCodeChunkModel:
    def test_to_ingest_dict(self) -> None:
        chunk = CodeChunk(
            file_path="main.py",
            content="def foo(): pass",
            chunk_index=0,
            source_type="code",
            language="python",
            symbol_name="foo",
            symbol_type="function",
            start_line=1,
            end_line=1,
            metadata={"extra": "value"},
        )
        d = chunk.to_ingest_dict()
        assert d["id"] is None
        assert d["content"] == "def foo(): pass"
        assert d["metadata"]["file_path"] == "main.py"
        assert d["metadata"]["symbol_name"] == "foo"
        assert d["metadata"]["extra"] == "value"

    def test_defaults(self) -> None:
        chunk = CodeChunk(file_path="f.py", content="x")
        assert chunk.chunk_index == 0
        assert chunk.source_type == "unknown"
        assert chunk.symbol_name is None
