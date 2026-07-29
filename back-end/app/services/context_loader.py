"""Load global context (PROJECT_SCHEMA.json, PROJECT_REPORT.md, REPOSITORY_PROFILE.json) from disk."""

import json
from pathlib import Path
from typing import Any

from app.config import get_settings


def _find_output_dir(analysis_id: str | None) -> Path | None:
    if not analysis_id:
        return None
    settings = get_settings()
    output_root = Path(settings.output_dir)
    if not output_root.exists():
        return None
    for child in output_root.iterdir():
        if child.is_dir() and analysis_id in child.name:
            return child
    return None


def load_schema_context(analysis_id: str | None) -> str | None:
    """Load PROJECT_SCHEMA.json from the output directory for the given analysis_id.

    Returns a formatted string with the schema content, or None if not found.
    """
    out = _find_output_dir(analysis_id)
    if not out:
        return None
    schema_path = out / "PROJECT_SCHEMA.json"
    if not schema_path.exists():
        return None
    try:
        data = json.loads(schema_path.read_text(encoding="utf-8"))
        lines = []
        for key, value in data.items():
            if isinstance(value, list):
                lines.append(f"  {key}:")
                for item in value:
                    lines.append(f"    - {item}")
            elif isinstance(value, dict):
                lines.append(f"  {key}:")
                for k, v in value.items():
                    lines.append(f"    {k}: {v}")
            else:
                lines.append(f"  {key}: {value}")
        return "\n".join(lines)
    except Exception:
        return None


def load_report_context(analysis_id: str | None) -> str | None:
    """Load PROJECT_REPORT.md from the output directory for the given analysis_id.

    Returns the first 2000 characters of the report, or None if not found.
    """
    out = _find_output_dir(analysis_id)
    if not out:
        return None
    report_path = out / "PROJECT_REPORT.md"
    if not report_path.exists():
        return None
    try:
        return report_path.read_text(encoding="utf-8")[:2000]
    except Exception:
        return None


def load_profile_context(analysis_id: str | None) -> str | None:
    """Load REPOSITORY_PROFILE.json as a formatted string."""
    out = _find_output_dir(analysis_id)
    if not out:
        return None
    profile_path = out / "REPOSITORY_PROFILE.json"
    if not profile_path.exists():
        return None
    try:
        data = json.loads(profile_path.read_text(encoding="utf-8"))
        lines = [
            f"Profile type: {data.get('profile_type', 'unknown')}",
            f"Confidence: {data.get('confidence', 0)}",
        ]
        langs = data.get('detected_languages', [])
        if langs:
            lines.append(f"Languages: {', '.join(langs)}")
        fws = data.get('detected_frameworks', [])
        if fws:
            lines.append(f"Frameworks: {', '.join(fws)}")
        return "\n".join(lines)
    except Exception:
        return None
