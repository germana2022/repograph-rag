import json
from pathlib import Path

import pytest

from app.services.context_loader import load_report_context, load_schema_context


class TestLoadSchemaContext:
    def test_none_analysis_id(self) -> None:
        assert load_schema_context(None) is None

    def test_schema_found(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "output"))
        monkeypatch.setenv("CHAT_API_KEY", "test-key")
        from app.config import get_settings
        get_settings.cache_clear()

        out = tmp_path / "output" / "repo_test123"
        out.mkdir(parents=True)
        schema = {"project_name": "Test", "project_purpose": "Testing"}
        (out / "PROJECT_SCHEMA.json").write_text(json.dumps(schema), encoding="utf-8")

        result = load_schema_context("test123")
        assert result is not None
        assert "Test" in result
        assert "Testing" in result
        get_settings.cache_clear()

    def test_no_schema_file(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "output"))
        monkeypatch.setenv("CHAT_API_KEY", "test-key")
        from app.config import get_settings
        get_settings.cache_clear()

        out = tmp_path / "output" / "repo_test123"
        out.mkdir(parents=True)

        result = load_schema_context("test123")
        assert result is None
        get_settings.cache_clear()

    def test_output_dir_not_exists(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "nonexistent"))
        monkeypatch.setenv("CHAT_API_KEY", "test-key")
        from app.config import get_settings
        get_settings.cache_clear()

        result = load_schema_context("test123")
        assert result is None
        get_settings.cache_clear()


class TestLoadReportContext:
    def test_report_found(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "output"))
        monkeypatch.setenv("CHAT_API_KEY", "test-key")
        from app.config import get_settings
        get_settings.cache_clear()

        out = tmp_path / "output" / "repo_test123"
        out.mkdir(parents=True)
        (out / "PROJECT_REPORT.md").write_text("# Report\n\nSome content", encoding="utf-8")

        result = load_report_context("test123")
        assert result is not None
        assert "Report" in result
        get_settings.cache_clear()

    def test_no_report(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "output"))
        monkeypatch.setenv("CHAT_API_KEY", "test-key")
        from app.config import get_settings
        get_settings.cache_clear()

        result = load_report_context("test123")
        assert result is None
        get_settings.cache_clear()
