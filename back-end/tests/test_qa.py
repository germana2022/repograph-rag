"""Tests for qa.py — warning detection and source formatting."""

from app.qa import _detect_warnings, _format_sources_for_prompt


class TestDetectWarnings:
    def test_no_warnings_when_everything_ok(self) -> None:
        results = [
            {"path": "src/main.py", "source_type": "code", "symbol_name": "SampleFunction",
             "match_reason": "symbol_name_exact_match", "start_line": 10, "end_line": 25},
        ]
        warnings = _detect_warnings("Explain SampleFunction", results, had_schema_context=False)
        assert warnings == []

    def test_missing_requested_file(self) -> None:
        results = [{"path": "src/other.py", "source_type": "code"}]
        warnings = _detect_warnings("Revisa openapi.yaml", results, had_schema_context=False)
        assert any(w.type == "missing_requested_file" and w.value == "openapi.yaml" for w in warnings)

    def test_missing_requested_symbol(self) -> None:
        results = [{"path": "src/lib.py", "source_type": "code", "symbol_name": "other_func",
                     "match_reason": "semantic_match"}]
        warnings = _detect_warnings("Explain SomeFunction", results, had_schema_context=False)
        assert any(w.type == "missing_requested_symbol" and "SomeFunction" in str(w.value) for w in warnings)

    def test_symbol_found_no_warning(self) -> None:
        results = [{"path": "src/lib.py", "source_type": "code", "symbol_name": "SampleFunction",
                     "match_reason": "symbol_name_exact_match"}]
        warnings = _detect_warnings("Explain SampleFunction", results, had_schema_context=False)
        missing_symbol = [w for w in warnings if w.type == "missing_requested_symbol"]
        assert missing_symbol == []

    def test_missing_line_metadata(self) -> None:
        results = [{"path": "src/lib.py", "source_type": "code", "symbol_name": "fn",
                     "start_line": None, "end_line": None}]
        warnings = _detect_warnings("Where is the function fn defined? lines?", results, had_schema_context=False)
        assert any(w.type == "missing_line_metadata" for w in warnings)

    def test_line_metadata_present_no_warning(self) -> None:
        results = [{"path": "src/lib.py", "source_type": "code", "symbol_name": "fn",
                     "start_line": 10, "end_line": 25}]
        warnings = _detect_warnings("Where is fn defined?", results, had_schema_context=False)
        line_warnings = [w for w in warnings if w.type == "missing_line_metadata"]
        assert line_warnings == []

    def test_schema_only_answer(self) -> None:
        results = [{"path": "PROJECT_SCHEMA.json", "source_type": "schema", "symbol_name": None}]
        warnings = _detect_warnings("What is the architecture?", results, had_schema_context=True)
        assert any(w.type == "schema_only_answer" for w in warnings)

    def test_no_schema_warning_when_code_sources_exist(self) -> None:
        results = [{"path": "src/main.py", "source_type": "code", "symbol_name": "main"}]
        warnings = _detect_warnings("What is the architecture?", results, had_schema_context=True)
        schema_warnings = [w for w in warnings if w.type == "schema_only_answer"]
        assert schema_warnings == []


class TestFormatSourcesForPrompt:
    def test_formats_single_source(self) -> None:
        results = [{
            "path": "src/main.py",
            "source_type": "code",
            "language": "python",
            "symbol_name": "main",
            "symbol_type": "function",
            "start_line": 1,
            "end_line": 10,
            "match_reason": "symbol_name_exact_match",
            "content": "def main(): pass",
        }]
        formatted = _format_sources_for_prompt(results)
        assert "file_path: src/main.py" in formatted
        assert "source_type: code" in formatted
        assert "language: python" in formatted
        assert "symbol_name: main" in formatted
        assert "match_reason: symbol_name_exact_match" in formatted
        assert "start_line: 1" in formatted
        assert "end_line: 10" in formatted
        assert "content:\ndef main(): pass" in formatted

    def test_formats_source_without_lines(self) -> None:
        results = [{
            "path": "src/lib.py",
            "source_type": "code",
            "language": "python",
            "symbol_name": "helper",
            "symbol_type": "function",
            "start_line": None,
            "end_line": None,
            "match_reason": "semantic_match",
            "content": "def helper(): pass",
        }]
        formatted = _format_sources_for_prompt(results)
        assert "start_line:" not in formatted
        assert "end_line:" not in formatted

    def test_formats_multiple_sources(self) -> None:
        results = [
            {"path": "a.py", "source_type": "code", "language": "python",
             "symbol_name": "fn1", "symbol_type": "function",
             "start_line": 1, "end_line": 5, "match_reason": "exact", "content": "def fn1(): pass"},
            {"path": "b.py", "source_type": "test", "language": "python",
             "symbol_name": "test_fn1", "symbol_type": "test_function",
             "start_line": 10, "end_line": 15, "match_reason": "partial", "content": "def test_fn1(): pass"},
        ]
        formatted = _format_sources_for_prompt(results)
        assert "[Source 1]" in formatted
        assert "[Source 2]" in formatted
        assert "a.py" in formatted
        assert "b.py" in formatted
        assert "---" in formatted
