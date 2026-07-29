import json
from pathlib import Path

import pytest

from app.nodes.save_artifacts import save_artifacts_node
from app.state import CodeResearchState


def test_save_artifacts_creates_report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "output"))
    monkeypatch.setenv("CHAT_API_KEY", "test-key")

    from app.config import get_settings
    get_settings.cache_clear()

    state: CodeResearchState = {
        "repo_url": "https://github.com/owner/repo",
        "analysis_id": "test-analysis-123",
        "repo_name": "test-repo",
        "directory_tree": "test-repo/\n└── main.py\n",
        "extracted_files": {"src/main.py": "print('hello')", "tests/test_api.py": "def test(): pass"},
        "detected_stack": ["Python"],
        "project_type": "Python API",
        "project_schema": {
            "project_name": "Test Project",
            "project_purpose": "Testing purposes",
            "architecture_summary": "Simple Python project",
            "core_technologies": ["Python"],
            "entry_points": ["src/main.py"],
            "testing_status": "Has tests",
            "key_dependencies": ["pytest"],
            "important_directories": ["src/", "tests/"],
            "rag_ingestion_priority": ["src/"],
            "excluded_paths": [],
            "risks_or_unknowns": ["None"],
        },
        "chunks": [
            {
                "id": "test-analysis-123:src/main.py:0",
                "content": "print('hello')",
                "metadata": {
                    "analysis_id": "test-analysis-123",
                    "repo_url": "https://github.com/owner/repo",
                    "repo_name": "test-repo",
                    "path": "src/main.py",
                    "chunk_index": 0,
                },
            },
            {
                "id": "test-analysis-123:tests/test_api.py:0",
                "content": "def test(): pass",
                "metadata": {
                    "analysis_id": "test-analysis-123",
                    "repo_url": "https://github.com/owner/repo",
                    "repo_name": "test-repo",
                    "path": "tests/test_api.py",
                    "chunk_index": 0,
                },
            },
        ],
        "indexed_count": 2,
        "status": "chunks_indexed",
    }

    result = save_artifacts_node(state)
    output_dir = Path(result["output_dir"])

    assert (output_dir / "PROJECT_REPORT.md").exists()
    assert (output_dir / "PROJECT_SCHEMA.json").exists()
    assert (output_dir / "repo_tree.txt").exists()
    assert (output_dir / "extracted_files_summary.json").exists()

    report = (output_dir / "PROJECT_REPORT.md").read_text(encoding="utf-8")
    assert "Test Project" in report
    assert "Testing purposes" in report
    assert "Simple Python project" in report
    assert "Python" in report
    assert "src/main.py" in report
    assert "Has tests" in report
    assert "pytest" in report
    assert "src/" in report
    assert "test-analysis-123" in report
    assert "Indexed chunks" in report
    assert "BAAI/bge-small-en-v1.5" in report
    assert "code_research_chunks" in report
    assert "src/main.py" in report
    assert "tests/test_api.py" in report
    assert "Chunking Summary" in report
    assert "smart_code_chunking" in report

    schema_file = output_dir / "PROJECT_SCHEMA.json"
    schema_data = json.loads(schema_file.read_text(encoding="utf-8"))
    assert schema_data["project_name"] == "Test Project"

    tree_file = output_dir / "repo_tree.txt"
    assert "test-repo/" in tree_file.read_text(encoding="utf-8")

    summary_file = output_dir / "extracted_files_summary.json"
    summary = json.loads(summary_file.read_text(encoding="utf-8"))
    assert "src/main.py" in summary
    assert "tests/test_api.py" in summary

    get_settings.cache_clear()
