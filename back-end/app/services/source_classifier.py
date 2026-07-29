"""Classify the type of a source (code, test, doc, config, etc.) from its file path."""

import re
from pathlib import PurePosixPath


CODE_EXTENSIONS = {".py", ".ts", ".js", ".tsx", ".jsx", ".cs", ".java", ".go", ".rs", ".rb", ".kt", ".swift", ".dart"}
TEST_DIR_PATTERNS = [re.compile(r"^tests?/", re.IGNORECASE), re.compile(r"/tests?/", re.IGNORECASE)]
TEST_FILE_PATTERNS = [re.compile(r"^test_", re.IGNORECASE), re.compile(r"_test\b", re.IGNORECASE), re.compile(r"\.spec\.", re.IGNORECASE)]
DOC_EXTENSIONS = {".md", ".rst", ".txt"}
DOC_DIR_PATTERNS = [re.compile(r"^docs?/", re.IGNORECASE), re.compile(r"/docs?/", re.IGNORECASE)]
SCHEMA_PATHS = {"project_schema.json"}
REPORT_PATHS = {"project_report.md"}


def _is_test_file(filename: str) -> bool:
    """Check if a filename matches test patterns (test_*, *_test, *.spec.*)."""
    return any(p.search(filename) for p in TEST_FILE_PATTERNS)


def classify_source_type(file_path: str) -> str:
    """Return the source type for a given file path.

    Returns one of: ``code``, ``test``, ``doc``, ``config``, ``schema``, ``report``, ``unknown``.
    """
    if not file_path:
        return "unknown"

    low_path = file_path.replace("\\", "/").lower()
    filename = PurePosixPath(low_path).name

    if low_path in SCHEMA_PATHS or low_path.endswith("/project_schema.json"):
        return "schema"

    if low_path in REPORT_PATHS or low_path.endswith("/project_report.md"):
        return "report"

    ext = PurePosixPath(low_path).suffix

    if ext in {".yaml", ".yml", ".json", ".toml"} or "dockerfile" in low_path:
        if any(p.search(low_path) for p in DOC_DIR_PATTERNS):
            return "doc"
        return "config"

    if ext in DOC_EXTENSIONS:
        if any(p.search(low_path) for p in DOC_DIR_PATTERNS):
            return "doc"
        return "doc"

    if ext in CODE_EXTENSIONS:
        if any(p.search(low_path) for p in TEST_DIR_PATTERNS) or _is_test_file(filename):
            return "test"
        if any(p.search(low_path) for p in DOC_DIR_PATTERNS):
            return "doc"
        return "code"

    return "unknown"
