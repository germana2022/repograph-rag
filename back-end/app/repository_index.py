"""Persistent repository index using a local JSON file."""

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_settings

_INDEX_PATH = Path(".data") / "repositories_index.json"
_lock = threading.Lock()


def _ensure_index() -> dict[str, Any]:
    path = Path(get_settings().output_dir).parent / _INDEX_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(json.dumps({"repositories": []}), encoding="utf-8")
    return json.loads(path.read_text(encoding="utf-8"))


def _save_index(data: dict[str, Any]) -> None:
    path = Path(get_settings().output_dir).parent / _INDEX_PATH
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def get_all() -> list[dict[str, Any]]:
    with _lock:
        return _ensure_index().get("repositories", [])


def get_by_id(analysis_id: str) -> dict[str, Any] | None:
    for r in get_all():
        if r.get("analysis_id") == analysis_id:
            return r
    return None


def register(
    analysis_id: str,
    name: str,
    profile_type: str,
    repo_url: str = "",
    source_path: str = "",
    chunks_count: int = 0,
) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    entry = {
        "analysis_id": analysis_id,
        "name": name,
        "profile_type": profile_type,
        "status": "READY",
        "created_at": now,
        "updated_at": now,
        "repo_url": repo_url,
        "source_path": source_path,
        "chunks_count": chunks_count,
    }
    with _lock:
        data = _ensure_index()
        # Remove existing entry with same analysis_id (idempotent)
        data["repositories"] = [r for r in data["repositories"] if r.get("analysis_id") != analysis_id]
        data["repositories"].append(entry)
        _save_index(data)
    return entry


def remove(analysis_id: str) -> bool:
    with _lock:
        data = _ensure_index()
        before = len(data["repositories"])
        data["repositories"] = [r for r in data["repositories"] if r.get("analysis_id") != analysis_id]
        if len(data["repositories"]) == before:
            return False
        _save_index(data)
        return True
