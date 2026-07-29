"""File-aware + Symbol-aware retrieval: detect file paths, code symbols in questions, then re-rank results."""

import re
from pathlib import PurePosixPath
from typing import Any

# ── Well-known filenames (always treated as files, never as symbols) ──
_WELL_KNOWN_FILENAMES: set[str] = {
    "dockerfile", "makefile", "readme", "readme.md",
    "package.json", "requirements.txt", "pyproject.toml", "pom.xml",
    "build.gradle", "settings.gradle", "pubspec.yaml", "schema.prisma",
    "docker-compose.yml", "docker-compose.yaml", "openapi.yaml", "openapi.yml",
    "tsconfig.json", "vite.config.ts", "vite.config.js", "next.config.js",
    "angular.json", ".env", ".env.example",
    "program.cs", "startup.cs", "app.config", "web.config",
}

# ── File extensions to detect ──
_FILE_EXT_PATTERN = re.compile(
    r"\.(?:py|ts|tsx|js|jsx|mjs|cjs|cs|java|go|dart|php|rb|rs|kt|swift|cpp|c|h|hpp"
    r"|json|yaml|yml|toml|xml|md|txt|prisma|sql|env|lock|gradle|sln|csproj|vbproj|fsproj"
    r"|css|scss|sass|less|html|vue|svelte|astro"
    r"|config|cfg|ini|conf"
    r")\b",
    re.IGNORECASE,
)

_FILE_PATTERN = re.compile(
    r'(?:^|\s)(?:el\s+)?(?:archivo\s+)?["\']?'
    r'([a-zA-Z0-9_./\\\-]+\.(?:py|ts|tsx|js|jsx|mjs|cjs|cs|java|go|dart|php|rb|rs|kt|swift'
    r'|cpp|c|h|hpp|json|yaml|yml|toml|xml|md|txt|prisma|sql|env|lock|gradle|sln|csproj'
    r'|vbproj|fsproj|css|scss|sass|less|html|vue|svelte|astro|config|cfg|ini|conf'
    r'))["\']?(?:\s|$)',
    re.MULTILINE | re.IGNORECASE,
)

# Regex to check if a token ends with a known file extension
_HAS_FILE_EXT = re.compile(
    r"\.(?:py|ts|tsx|js|jsx|mjs|cjs|cs|java|go|dart|php|rb|rs|kt|swift"
    r"|cpp|c|h|hpp|json|yaml|yml|toml|xml|md|txt|prisma|sql|env|lock|gradle|sln|csproj"
    r"|vbproj|fsproj|css|scss|sass|less|html|vue|svelte|astro|config|cfg|ini|conf"
    r")$",
    re.IGNORECASE,
)

_STOP_WORDS: set[str] = {
    "funcion", "función", "function", "functions",
    "clase", "class", "classes",
    "metodo", "método", "method", "methods",
    "archivo", "file", "files",
    "endpoint", "endpoints",
    "explica", "explain", "describe", "descripcion",
    "donde", "where", "dónde",
    "que", "qué", "what", "which",
    "hace", "does", "do",
    "linea", "línea", "line", "lines", "líneas",
    "test", "tests", "testing",
    "project", "schema", "code",
    "como", "cómo", "how",
    "revisa", "review", "check",
    "componente", "component", "components",
    "definido", "defined", "define",
    "implementa", "implement", "implements",
    "cubre", "cover", "covers", "covering",
    "validan", "validate", "validates",
    "usan", "use", "uses", "using",
    "nombre", "name", "names",
    "tipo", "type", "types",
    "valor", "value", "values",
    "retorna", "return", "returns",
    "recibe", "receive", "receives", "accept", "accepts",
    "parametro", "parámetro", "parameter", "parameters",
    "argumento", "argument", "arguments",
    "podria", "podrías", "could", "would", "should",
    "quiero", "want", "necesito", "need",
    "ayuda", "help", "ayudame", "helpme",
    "ejemplo", "example", "examples",
    "ver", "see", "mirar", "look",
    "todo", "all", "todos",
    "algun", "algún", "some", "any",
}

# ── Helpers ──


def _is_stop_word(word: str) -> bool:
    return word.lower() in _STOP_WORDS


def _looks_like_code_symbol(word: str) -> bool:
    if not word or len(word) < 2:
        return False
    if not re.search(r"[a-zA-Z_]", word):
        return False
    if word.isupper() and len(word) > 1:
        return False
    return True


def _filename_from_path(path: str) -> str:
    return PurePosixPath(path.replace("\\", "/")).name.lower()


def _has_directory(path: str) -> bool:
    return "/" in path.replace("\\", "/")


def _strlower(s: str) -> str:
    return s.replace("\\", "/").lower()


# ── Public API: entity extraction ──


def parse_question_entities(question: str) -> dict[str, list[str]]:
    """Extract entities from a question.

    Returns::

        {
            "requested_files": [...],   # file paths / filenames
            "requested_symbols": [...],  # code symbol candidates
        }

    ``requested_files`` and ``requested_symbols`` are mutually exclusive:
    a token classified as a file NEVER appears in symbols.
    """
    requested_files = _extract_file_entities(question)
    file_set = {_strlower(f) for f in requested_files}

    requested_symbols = _extract_symbol_entities(question, file_set)

    return {
        "requested_files": requested_files,
        "requested_symbols": requested_symbols,
    }


def _extract_file_entities(question: str) -> list[str]:
    """Extract file paths and filenames from a question.

    Includes:
    - Paths with extensions like ``src/main.py``, ``route.ts``
    - Well-known filenames like ``Dockerfile``, ``README``
    """
    found: set[str] = set()
    raw = question.strip()

    # 1. Extensions-based file paths
    for m in _FILE_PATTERN.finditer(raw):
        fname = m.group(1).strip("\"'")
        normalized = fname.replace("\\", "/")
        found.add(normalized)

    # 2. Well-known filenames (no extension needed)
    token_pattern = re.compile(r"\b([a-zA-Z_][a-zA-Z0-9_.-]*)\b")
    for m in token_pattern.finditer(raw):
        token = m.group(1)
        low = token.lower()
        if low in _WELL_KNOWN_FILENAMES and token not in found:
            found.add(token)

    # 3. Special: "file" keyword followed by a token
    for m in re.finditer(
        r"\b(?:archivo|file)\s+(?:llamado|called|named)?\s*([a-zA-Z_][a-zA-Z0-9_.-]*)",
        raw,
        re.IGNORECASE,
    ):
        token = m.group(1)
        if token not in found:
            found.add(token)

    return sorted(found, key=str.lower)


def _is_filename_token(token: str, file_set: set[str]) -> bool:
    """Check if a token or its base name is already classified as a file."""
    low = _strlower(token)
    if low in file_set:
        return True
    base = _filename_from_path(token)
    if base and base != low and base in file_set:
        return True
    for f in file_set:
        if low == _filename_from_path(f):
            return True
    return False


def _extract_symbol_entities(question: str, file_set: set[str]) -> list[str]:
    """Extract code symbol candidates, excluding any token already classified as a file."""
    candidates: list[str] = []
    seen: set[str] = set()

    raw = question.strip()

    # 1. Dotted namespaces: ClassName.methodName, Namespace.Symbol
    for m in re.finditer(r"\b([a-zA-Z_][a-zA-Z0-9_]*\.[a-zA-Z_][a-zA-Z0-9_]+)\b", raw):
        name = m.group(1)
        if name in seen:
            continue
        # Reject if last segment looks like a file extension (e.g. main.py → reject)
        if _HAS_FILE_EXT.search(name):
            continue
        if any(_is_filename_token(part, file_set) for part in name.split(".")):
            continue
        if _looks_like_code_symbol(name):
            candidates.append(name)
            seen.add(name)

    # Helper: reject any candidate that looks like a filename with extension
    def _has_known_extension(token: str) -> bool:
        return bool(_HAS_FILE_EXT.search(token))

    # 2. Parenthesized: symbol()
    for m in re.finditer(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s*\(", raw):
        name = m.group(1)
        if name in seen or _is_filename_token(name, file_set) or _has_known_extension(name):
            continue
        if not _is_stop_word(name) and _looks_like_code_symbol(name):
            candidates.append(name)
            seen.add(name)

    # 3. Backtick-quoted
    for m in re.finditer(r"`([a-zA-Z_][a-zA-Z0-9_.]*)`", raw):
        name = m.group(1)
        if name in seen or _is_filename_token(name, file_set) or _has_known_extension(name):
            continue
        candidates.append(name)
        seen.add(name)

    # 4. Quote-quoted
    for m in re.finditer(r"""["']([a-zA-Z_][a-zA-Z0-9_.]*)["']""", raw):
        name = m.group(1)
        if name in seen or _is_filename_token(name, file_set) or _has_known_extension(name):
            continue
        if not _is_stop_word(name) and _looks_like_code_symbol(name):
            candidates.append(name)
            seen.add(name)

    # 5. Keyword-prefixed
    keyword_pairs = [
        r"\b(?:funci[oó]n|función|function|fn)\s+([a-zA-Z_][a-zA-Z0-9_]*)",
        r"\b(?:clase|class)\s+([a-zA-Z_][a-zA-Z0-9_]*)",
        r"\b(?:m[eé]todo|method)\s+([a-zA-Z_][a-zA-Z0-9_]*)",
        r"\b(?:endpoint|route)\s+([a-zA-Z_][a-zA-Z0-9_]*)",
        r"\b(?:componente|component)\s+([a-zA-Z_][a-zA-Z0-9_]*)",
        r"\b(?:s[ií]mbolo|symbol)\s+([a-zA-Z_][a-zA-Z0-9_]*)",
    ]
    for pat in keyword_pairs:
        for m in re.finditer(pat, raw, re.IGNORECASE):
            name = m.group(1)
            if name in seen or _is_filename_token(name, file_set) or _has_known_extension(name):
                continue
            if not _is_stop_word(name) and _looks_like_code_symbol(name):
                candidates.append(name)
                seen.add(name)

    # 6. Standalone identifiers (snake_case, camelCase, PascalCase)
    for m in re.finditer(
        r"\b([a-z]+_[a-z0-9_]+|[a-z]+_[A-Z][a-zA-Z0-9_]*"
        r"|[a-z]+[A-Z][a-zA-Z0-9]*[a-z][a-zA-Z0-9]*"
        r"|[A-Z][a-z]+[A-Z][a-zA-Z0-9]*)"
        r"\b",
        raw,
    ):
        name = m.group(1)
        if name in seen or _is_filename_token(name, file_set) or _has_known_extension(name):
            continue
        if not _is_stop_word(name) and _looks_like_code_symbol(name):
            candidates.append(name)
            seen.add(name)

    # Final filter: remove any remaining tokens that look like filenames with extensions
    candidates = [c for c in candidates if not _has_known_extension(c)]

    return candidates


# ── Backward-compatible public API ──


def detect_file_references(question: str) -> list[str]:
    return parse_question_entities(question)["requested_files"]


def detect_symbol_references(question: str) -> list[str]:
    return parse_question_entities(question)["requested_symbols"]


def extract_symbol_candidates(question: str) -> list[str]:
    """Legacy: extract symbols (may include filenames)."""
    return parse_question_entities(question)["requested_symbols"]


# ── Path matching ──


def _classify_path_match(path: str, mentioned: str) -> str | None:
    norm_path = _strlower(path)
    norm_mentioned = _strlower(mentioned)
    if norm_path == norm_mentioned:
        return "explicit_file_path_match"
    if _has_directory(norm_mentioned) and norm_path.endswith("/" + norm_mentioned):
        return "explicit_file_path_match"
    if _filename_from_path(norm_path) == _filename_from_path(norm_mentioned):
        return "filename_match"
    return None


# ── Symbol matching ──


def _classify_symbol_match(symbol_name: str | None, candidates: list[str]) -> tuple[str | None, float]:
    if not symbol_name or not candidates:
        return None, 0.0
    sn_lower = symbol_name.lower()
    for cand in candidates:
        if symbol_name == cand:
            return "symbol_name_exact_match", 1.0
    for cand in candidates:
        if sn_lower == cand.lower():
            return "symbol_name_case_insensitive_match", 0.8
    for cand in candidates:
        cand_lower = cand.lower()
        if cand_lower in sn_lower or sn_lower in cand_lower:
            return "symbol_name_partial_match", 0.5
        parts = cand.split(".")
        last = parts[-1].lower()
        if len(parts) > 1 and last == sn_lower:
            return "symbol_name_partial_match", 0.5
        if len(parts) > 1 and last in sn_lower:
            return "symbol_name_partial_match", 0.5
    return None, 0.0


# ── Ranking ──

_TIER_SYMBOL_EXACT_DEFINITION = 0
_TIER_SYMBOL_EXACT_OTHER = 1
_TIER_PATH_EXACT = 2
_TIER_FILENAME = 3
_TIER_SYMBOL_CASE_INSENSITIVE = 4
_TIER_SYMBOL_PARTIAL = 5
_TIER_SEMANTIC = 6

_DEFINITION_SOURCE_TYPES = {"code", "test", "doc", "config"}


def _rerank_tier_and_score(
    path_reason: str | None,
    sym_reason: str | None,
    sym_source_type: str,
    base_score: float,
) -> tuple[int, float]:
    if sym_reason == "symbol_name_exact_match":
        if sym_source_type in _DEFINITION_SOURCE_TYPES:
            return _TIER_SYMBOL_EXACT_DEFINITION, base_score + 5.0
        return _TIER_SYMBOL_EXACT_OTHER, base_score + 4.5
    if path_reason == "explicit_file_path_match":
        return _TIER_PATH_EXACT, base_score * 2.0
    if path_reason == "filename_match":
        return _TIER_FILENAME, base_score * 1.5
    if sym_reason == "symbol_name_case_insensitive_match":
        return _TIER_SYMBOL_CASE_INSENSITIVE, base_score + 4.0
    if sym_reason == "symbol_name_partial_match":
        return _TIER_SYMBOL_PARTIAL, base_score + 3.0
    return _TIER_SEMANTIC, base_score


def rerank_with_awareness(
    results: list[dict[str, Any]],
    question: str,
) -> list[dict[str, Any]]:
    entities = parse_question_entities(question)
    mentioned_paths = entities["requested_files"]
    symbol_candidates = entities["requested_symbols"]

    for r in results:
        path = r.get("path", "")
        symbol_name = r.get("symbol_name") or None
        source_type = r.get("source_type", r.get("metadata", {}).get("source_type", "unknown"))

        path_reason: str | None = None
        for m in mentioned_paths:
            reason = _classify_path_match(path, m)
            if reason == "explicit_file_path_match":
                path_reason = reason
                break
            if reason == "filename_match" and path_reason is None:
                path_reason = reason

        sym_reason, _ = _classify_symbol_match(symbol_name, symbol_candidates)
        base_score = r.get("score", 0.0)
        tier, tier_score = _rerank_tier_and_score(path_reason, sym_reason, source_type, base_score)

        r["reranked_score"] = round(tier_score, 4)
        r["match_reason"] = sym_reason or path_reason or "semantic_match"
        r["_rank_tier"] = tier

    results.sort(key=lambda x: (x["_rank_tier"], -x["reranked_score"]))
    return results
