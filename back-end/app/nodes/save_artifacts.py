import json
from collections import Counter, defaultdict
from pathlib import Path

from app.config import get_settings
from app.services.openapi_validator import validate_openapi
from app.state import CodeResearchState


def save_artifacts_node(state: CodeResearchState) -> CodeResearchState:
    settings = get_settings()
    analysis_id = state.get("analysis_id", "unknown-analysis")
    repo_name = state.get("repo_name", "repo")
    output_dir = Path(settings.output_dir) / f"{repo_name}_{analysis_id}"
    output_dir.mkdir(parents=True, exist_ok=True)

    (output_dir / "repo_tree.txt").write_text(state.get("directory_tree", ""), encoding="utf-8")
    (output_dir / "PROJECT_SCHEMA.json").write_text(
        json.dumps(state.get("project_schema", {}), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (output_dir / "extracted_files_summary.json").write_text(
        json.dumps(list(state.get("extracted_files", {}).keys()), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    profile = state.get("repository_profile", {})
    (output_dir / "REPOSITORY_PROFILE.json").write_text(
        json.dumps(profile, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    schema = state.get("project_schema", {})
    chunks = state.get("chunks", [])
    indexed_count = state.get("indexed_count", 0)

    file_chunk_counts: Counter = Counter()
    file_languages: dict[str, set[str]] = defaultdict(set)
    symbol_types: Counter = Counter()
    file_symbols: dict[str, list[tuple[str, str, int, int]]] = defaultdict(list)

    for c in chunks:
        meta = c.get("metadata", {})
        fpath = meta.get("file_path", meta.get("path", "unknown"))
        file_chunk_counts[fpath] += 1
        lang = meta.get("language")
        if lang:
            file_languages[fpath].add(lang)
        st = meta.get("symbol_type")
        if st:
            symbol_types[st] += 1
        sn = meta.get("symbol_name")
        if sn:
            sl = meta.get("start_line")
            el = meta.get("end_line")
            file_symbols[fpath].append((sn, st or "unknown", sl or 0, el or 0))

    indexed_files_lines = "\n".join(
        f"* `{path}` — {count} chunk(s)"
        for path, count in sorted(file_chunk_counts.items())
    )

    lang_lines = "\n".join(
        f"  - {lang}: {count} chunks"
        for lang, count in sorted(Counter(
            lang for langs in file_languages.values() for lang in langs
        ).items())
    )
    symbol_type_lines = "\n".join(
        f"  - {st}: {count}"
        for st, count in sorted(symbol_types.items())
    )

    indexed_symbols_lines = ""
    for fpath in sorted(file_symbols.keys()):
        indexed_symbols_lines += f"- `{fpath}`\n"
        for sn, st, sl, el in sorted(file_symbols[fpath], key=lambda x: x[2]):
            indexed_symbols_lines += f"  - {st}: `{sn}` lines {sl}-{el}\n"

    report = f"# Project Analysis Report\n\n"
    report += f"**Analysis ID:** `{analysis_id}`\n\n"
    report += f"---\n\n"
    report += f"## Project\n\n{schema.get('project_name', repo_name)}\n\n"
    report += f"## Purpose\n\n{schema.get('project_purpose', 'No determinado')}\n\n"
    report += f"## Architecture Summary\n\n{schema.get('architecture_summary', 'No determinado')}\n\n"
    report += f"## Core Technologies\n\n"
    techs = schema.get("core_technologies", [])
    if techs:
        report += "\n".join(f"* {t}" for t in techs) + "\n\n"
    else:
        report += "* No determinado\n\n"

    report += f"## Entry Points\n\n"
    entries = schema.get("entry_points", [])
    if entries:
        report += "\n".join(f"* {e}" for e in entries) + "\n\n"
    else:
        report += "* No determinado\n\n"

    report += f"## Testing Status\n\n{schema.get('testing_status', 'No determinado')}\n\n"

    report += f"## Key Dependencies\n\n"
    deps = schema.get("key_dependencies", [])
    if deps:
        report += "\n".join(f"* {d}" for d in deps) + "\n\n"
    else:
        report += "* No determinado\n\n"

    report += f"## Important Directories\n\n"
    dirs = schema.get("important_directories", [])
    if dirs:
        report += "\n".join(f"* {d}" for d in dirs) + "\n\n"
    else:
        report += "* No determinado\n\n"

    report += f"## RAG Ingestion Priority\n\n"
    rag_priority = schema.get("rag_ingestion_priority", [])
    if rag_priority:
        report += "\n".join(f"* {r}" for r in rag_priority) + "\n\n"
    else:
        report += "* No determinado\n\n"

    report += f"## Excluded Paths\n\n"
    excluded = schema.get("excluded_paths", [])
    if excluded:
        report += "\n".join(f"* {e}" for e in excluded) + "\n\n"
    else:
        report += "* No determinado\n\n"

    report += f"## Risks or Unknowns\n\n"
    risks = schema.get("risks_or_unknowns", [])
    if risks:
        report += "\n".join(f"* {r}" for r in risks) + "\n\n"
    else:
        report += "* No determinado\n\n"

    report += f"---\n\n"
    report += f"## Vector Ingestion\n\n"
    report += f"* **Indexed chunks:** {indexed_count}\n"
    report += f"* **Embedding model:** {settings.embedding_model}\n"
    report += f"* **Qdrant collection:** `{settings.qdrant_collection}`\n"
    report += f"* **Chat model:** {settings.chat_model}\n\n"

    if profile:
        report += f"## Repository Profile\n\n"
        report += f"* **Profile type:** {profile.get('profile_type', 'unknown')}\n"
        report += f"* **Confidence:** {profile.get('confidence', 0)}\n"
        langs = profile.get('detected_languages', [])
        if langs:
            report += f"* **Languages:**\n" + "\n".join(f"  - {l}" for l in langs) + "\n"
        fws = profile.get('detected_frameworks', [])
        if fws:
            report += f"* **Frameworks:**\n" + "\n".join(f"  - {f}" for f in fws) + "\n"
        pms = profile.get('package_managers', [])
        if pms:
            report += f"* **Package managers:**\n" + "\n".join(f"  - {p}" for p in pms) + "\n"
        reasons = profile.get('detection_reasons', [])
        if reasons:
            report += f"* **Detection reasons:**\n" + "\n".join(f"  - {r}" for r in reasons) + "\n\n"

    report += f"## Chunking Summary\n\n"
    report += f"* **Strategy:** smart_code_chunking\n"
    report += f"* **Total chunks:** {indexed_count}\n"
    if lang_lines:
        report += f"* **Languages detected:**\n{lang_lines}\n"
    if symbol_type_lines:
        report += f"* **Symbol types:**\n{symbol_type_lines}\n"

    if indexed_symbols_lines:
        report += f"\n## Indexed Symbols\n\n{indexed_symbols_lines}"

    report += f"## Indexed Files\n\n"
    report += indexed_files_lines + "\n"

    extracted_files = state.get("extracted_files", {})
    try:
        openapi_result = validate_openapi(extracted_files)
        if openapi_result["detected"]:
            report += f"\n---\n\n## OpenAPI Validation\n\n"
            report += f"* **OpenAPI file detected:** `{openapi_result['openapi_path']}`\n"
            report += f"* **Declared paths:** {len(openapi_result['declared_paths'])}\n"
            report += f"* **Code routes detected:** {len(openapi_result['code_routes'])}\n"
            if openapi_result["warnings"]:
                report += f"* **Warnings:**\n"
                for w in openapi_result["warnings"]:
                    report += f"  * {w}\n"
    except Exception:
        pass

    (output_dir / "PROJECT_REPORT.md").write_text(report, encoding="utf-8")

    return {**state, "output_dir": str(output_dir), "status": "completed"}
