from app.schemas import (
    AnalyzeRepositoryRequest,
    AnalyzeRepositoryResponse,
    AskRequest,
    AskResponse,
    AskSource,
    AskWarning,
    ChunkInfo,
    ChunksListResponse,
    FileInfo,
    FilesListResponse,
    SearchRequest,
    SearchResponse,
    SearchResult,
)


class TestAskResponse:
    def test_ask_response_with_sources(self) -> None:
        sources = [
            AskSource(
                file_path="src/main.py",
                chunk_id="abc:src/main.py:0",
                score=0.85,
                content_preview="from fastapi import FastAPI...",
                language="python",
                symbol_name="list_users",
                symbol_type="fastapi_endpoint",
                start_line=10,
                end_line=20,
            )
        ]
        response = AskResponse(
            question="How is the API configured?",
            analysis_id="abc123",
            answer="The API is configured using FastAPI.",
            sources=sources,
        )
        assert response.question == "How is the API configured?"
        assert response.analysis_id == "abc123"
        assert len(response.sources) == 1
        assert response.sources[0].file_path == "src/main.py"
        assert response.sources[0].score == 0.85
        assert response.sources[0].language == "python"
        assert response.sources[0].symbol_name == "list_users"
        assert response.sources[0].symbol_type == "fastapi_endpoint"

    def test_ask_response_with_warnings(self) -> None:
        warnings = [
            AskWarning(type="missing_requested_file", message="File not found.", value="openapi.yaml"),
            AskWarning(type="missing_requested_symbol", message="Symbol not found.", value="SomeFunction"),
        ]
        response = AskResponse(
            question="Test?",
            answer="Answer.",
            sources=[],
            warnings=warnings,
        )
        assert len(response.warnings) == 2
        assert response.warnings[0].type == "missing_requested_file"
        assert response.warnings[0].value == "openapi.yaml"
        assert response.warnings[1].type == "missing_requested_symbol"

    def test_ask_response_default_warnings_empty(self) -> None:
        response = AskResponse(
            question="Test?",
            answer="Answer.",
            sources=[],
        )
        assert response.warnings == []

    def test_ask_response_no_analysis_id(self) -> None:
        response = AskResponse(
            question="Test?",
            answer="Answer.",
            sources=[],
        )
        assert response.analysis_id is None
        assert response.sources == []


class TestChunksListResponse:
    def test_chunks_list_response(self) -> None:
        chunks = [
            ChunkInfo(
                chunk_id="abc:main.py:0",
                file_path="main.py",
                chunk_index=0,
                source_type="code",
                language="python",
                symbol_name="foo",
                symbol_type="function",
                start_line=1,
                end_line=5,
                content_preview="from fastapi...",
                content_length=1200,
            )
        ]
        response = ChunksListResponse(
            analysis_id="abc123",
            count=1,
            chunks=chunks,
        )
        assert response.analysis_id == "abc123"
        assert response.count == 1
        assert response.chunks[0].chunk_id == "abc:main.py:0"
        assert response.chunks[0].content_length == 1200
        assert response.chunks[0].language == "python"
        assert response.chunks[0].symbol_name == "foo"


class TestFilesListResponse:
    def test_files_list_response(self) -> None:
        files = [
            FileInfo(file_path="src/main.py", chunks_count=5, languages=["python"], symbols_count=2),
            FileInfo(file_path="tests/test_api.py", chunks_count=3, languages=["python"], symbols_count=1),
        ]
        response = FilesListResponse(
            analysis_id="abc123",
            count=2,
            files=files,
        )
        assert response.analysis_id == "abc123"
        assert response.count == 2
        assert response.files[0].file_path == "src/main.py"
        assert response.files[1].chunks_count == 3
        assert response.files[0].languages == ["python"]


class TestSearchResult:
    def test_search_result(self) -> None:
        sr = SearchResult(
            score=0.9,
            path="src/main.py",
            chunk_id="abc:main:0",
            content="some content",
            metadata={"analysis_id": "abc"},
            language="python",
            symbol_name="foo",
            symbol_type="function",
            start_line=1,
            end_line=5,
        )
        assert sr.score == 0.9
        assert sr.path == "src/main.py"
        assert sr.language == "python"
        assert sr.symbol_name == "foo"
        assert sr.symbol_type == "function"


class TestRequestModels:
    def test_analyze_repo_request_valid(self) -> None:
        req = AnalyzeRepositoryRequest(repo_url="https://github.com/owner/repo")
        assert "github.com/owner/repo" in str(req.repo_url)

    def test_search_request_defaults(self) -> None:
        req = SearchRequest(query="test query")
        assert req.limit == 5
        assert req.analysis_id is None

    def test_ask_request_defaults(self) -> None:
        req = AskRequest(question="test question")
        assert req.limit == 6
        assert req.analysis_id is None

    def test_analyze_response(self) -> None:
        resp = AnalyzeRepositoryResponse(
            analysis_id="abc",
            status="completed",
            repo_url="https://github.com/owner/repo",
            project_schema={},
            indexed_count=10,
            output_dir="output/repo_abc",
        )
        assert resp.analysis_id == "abc"
        assert resp.indexed_count == 10

    def test_search_response(self) -> None:
        resp = SearchResponse(query="test", results_count=0, results=[])
        assert resp.results_count == 0
