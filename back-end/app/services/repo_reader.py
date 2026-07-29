import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from app.config import get_settings
from app.services.file_filters import is_priority_file, is_text_candidate, should_skip_path


def validate_github_url(repo_url: str) -> None:
    parsed = urlparse(repo_url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only HTTP/HTTPS GitHub repository URLs are supported.")
    if "github.com" not in parsed.netloc.lower():
        raise ValueError("Only github.com repository URLs are supported in this MVP.")
    if len(parsed.path.strip("/").split("/")) < 2:
        raise ValueError("The URL must include owner and repository name.")


def get_repo_name(repo_url: str) -> str:
    path = urlparse(repo_url).path.strip("/")
    repo = path.split("/")[1]
    return repo.removesuffix(".git")


def clone_repo_to_temp(repo_url: str) -> tuple[tempfile.TemporaryDirectory[str], str]:
    validate_github_url(repo_url)
    temp_dir = tempfile.TemporaryDirectory(prefix="code-research-")
    repo_name = get_repo_name(repo_url)
    repo_path = Path(temp_dir.name) / repo_name
    result = subprocess.run(
        ["git", "clone", "--depth", "1", repo_url, str(repo_path)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        temp_dir.cleanup()
        raise RuntimeError(f"git clone failed: {result.stderr.strip()}")
    return temp_dir, str(repo_path)


def _build_tree_lines(
    directory: Path,
    root: Path,
    prefix: str,
    max_entries: int,
    depth: int,
    max_depth: int = 5,
) -> tuple[list[str], int]:
    lines: list[str] = []
    count = 0

    entries: list[Path] = sorted(
        p for p in directory.iterdir() if not should_skip_path(p)
    )
    dirs = [p for p in entries if p.is_dir()]
    files = [p for p in entries if p.is_file()]

    num_items = len(dirs) + len(files)

    for idx, entry in enumerate(files + dirs):
        if count >= max_entries:
            lines.append(f"{prefix}... tree truncated ...")
            return lines, count

        is_last = idx == num_items - 1
        connector = "└── " if is_last else "├── "

        if entry.is_dir():
            lines.append(f"{prefix}{connector}{entry.name}/")
            count += 1
            if depth < max_depth:
                extension = "    " if is_last else "│   "
                sub_lines, sub_count = _build_tree_lines(
                    entry, root, prefix + extension, max_entries - count, depth + 1, max_depth
                )
                lines.extend(sub_lines)
                count += sub_count
        else:
            lines.append(f"{prefix}{connector}{entry.name}")
            count += 1

    return lines, count


def build_directory_tree(repo_path: str, max_entries: int = 400) -> str:
    root = Path(repo_path)
    lines: list[str] = [root.name + "/"]
    sub_lines, count = _build_tree_lines(root, root, "", max_entries, 0)
    lines.extend(sub_lines)
    return "\n".join(lines)


def read_text_file(path: Path, max_chars: int) -> str:
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        return f"[Could not read file: {exc}]"
    return content[:max_chars]


def extract_key_files(repo_path: str) -> dict[str, str]:
    settings = get_settings()
    root = Path(repo_path)
    priority: list[Path] = []
    candidates: list[Path] = []

    for path in root.rglob("*"):
        if not path.is_file() or should_skip_path(path):
            continue
        if is_priority_file(path):
            priority.append(path)
        elif is_text_candidate(path) and any(part in {"src", "app", "api", "backend", "frontend", "tests", "test"} for part in path.parts):
            candidates.append(path)

    selected = sorted(priority, key=lambda p: str(p.relative_to(root)))
    selected.extend(sorted(candidates, key=lambda p: str(p.relative_to(root))))
    selected = selected[: settings.max_key_files]

    files: dict[str, str] = {}
    for path in selected:
        rel = str(path.relative_to(root))
        files[rel] = read_text_file(path, settings.max_file_chars)
    return files
