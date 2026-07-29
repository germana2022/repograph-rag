from app.prompts.qa_prompt import QA_PROMPT
from app.schemas import AskSource, AskWarning
from app.services.context_loader import load_profile_context, load_report_context, load_schema_context
from app.services.file_router import (
    detect_file_references,
    detect_symbol_references,
    parse_question_entities,
    rerank_with_awareness,
)
from app.services.llm_factory import build_chat_model
from app.services.source_classifier import classify_source_type
from app.services.vector_store import VectorStoreService


def _build_sources(results: list[dict]) -> list[AskSource]:
    sources = []
    for item in results:
        path = item.get("path", "")
        content = item.get("content", "")
        sources.append(
            AskSource(
                file_path=path,
                chunk_id=item.get("chunk_id", ""),
                score=item.get("score", 0.0),
                reranked_score=item.get("reranked_score"),
                source_type=item.get("source_type", classify_source_type(path)),
                language=item.get("language"),
                chunk_index=item.get("chunk_index", 0),
                symbol_name=item.get("symbol_name"),
                symbol_type=item.get("symbol_type"),
                start_line=item.get("start_line"),
                end_line=item.get("end_line"),
                match_reason=item.get("match_reason", "semantic_match"),
                content_preview=content[:300],
            )
        )
    return sources


def _merge_dedup(primary: list[dict], secondary: list[dict]) -> list[dict]:
    seen = {r.get("chunk_id", "") for r in primary}
    for r in secondary:
        if r.get("chunk_id") not in seen:
            primary.append(r)
            seen.add(r.get("chunk_id", ""))
    return primary


def _format_sources_for_prompt(results: list[dict]) -> str:
    """Format retrieved sources as structured blocks with metadata."""
    blocks = []
    for i, item in enumerate(results, 1):
        path = item.get("path", "?")
        st = item.get("source_type", classify_source_type(path))
        lang = item.get("language") or "?"
        sn = item.get("symbol_name") or "N/A"
        s_type = item.get("symbol_type") or "N/A"
        sl = item.get("start_line")
        el = item.get("end_line")
        mr = item.get("match_reason", "semantic_match")
        content = item.get("content", "")
        lines_info = f"lines: {sl}-{el}" if sl is not None and el is not None else ""
        block = (
            f"[Source {i}]\n"
            f"file_path: {path}\n"
            f"source_type: {st}\n"
            f"language: {lang}\n"
            f"symbol_name: {sn}\n"
            f"symbol_type: {s_type}\n"
            f"match_reason: {mr}\n"
            + (f"start_line: {sl}\n" if sl is not None else "")
            + (f"end_line: {el}\n" if el is not None else "")
            + f"content:\n{content}\n"
        )
        blocks.append(block)
    return "\n---\n".join(blocks)


def _detect_warnings(
    question: str,
    results: list[dict],
    had_schema_context: bool,
) -> list[AskWarning]:
    """Detect conditions that warrant warnings in the /ask response.

    Uses ``parse_question_entities`` to separate files from symbols,
    so filenames never generate false ``missing_requested_symbol`` warnings.
    """
    warnings: list[AskWarning] = []
    entities = parse_question_entities(question)
    requested_files = entities["requested_files"]
    requested_symbols = entities["requested_symbols"]

    # Only check files against path matches
    for mf in requested_files:
        norm = mf.replace("\\", "/").lower()
        found = any(norm == r.get("path", "").replace("\\", "/").lower() for r in results)
        if not found:
            warnings.append(AskWarning(
                type="missing_requested_file",
                message="Requested file was not found in retrieved sources.",
                value=mf,
            ))

    # Only check symbols (filenames already excluded by parse_question_entities)
    for sc in requested_symbols:
        found = False
        for r in results:
            sn = r.get("symbol_name")
            if sn and sn.lower() == sc.lower():
                found = True
                break
            mr = r.get("match_reason", "")
            if mr in ("symbol_name_exact_match", "symbol_name_case_insensitive_match"):
                found = True
                break
        if not found:
            warnings.append(AskWarning(
                type="missing_requested_symbol",
                message="Requested symbol was not found with an exact or strong match.",
                value=sc,
            ))

    asks_lines = any(w in question.lower() for w in ["line", "línea", "líneas", "lines", "where is", "dónde está", "ubicación"])
    if asks_lines:
        has_line_meta = any(
            r.get("start_line") is not None and r.get("end_line") is not None
            for r in results
        )
        if not has_line_meta:
            warnings.append(AskWarning(
                type="missing_line_metadata",
                message="Question asks for line numbers but no source has start_line/end_line metadata.",
                value=None,
            ))

    has_code_sources = any(
        r.get("source_type") in ("code", "test", "doc", "config")
        for r in results
    )
    if not has_code_sources and had_schema_context:
        warnings.append(AskWarning(
            type="schema_only_answer",
            message="No code-level sources retrieved; answer is based solely on ProjectSchema.",
            value=None,
        ))

    return warnings


def search_code(
    query: str,
    limit: int = 5,
    analysis_id: str | None = None,
) -> list[dict]:
    vector_store = VectorStoreService()
    results = vector_store.search(query=query, limit=limit, analysis_id=analysis_id)

    entities = parse_question_entities(query)
    if analysis_id and entities["requested_symbols"]:
        symbol_matches = vector_store.find_chunks_by_symbol_names(
            analysis_id=analysis_id,
            symbol_names=entities["requested_symbols"],
            limit=limit,
        )
        results = _merge_dedup(symbol_matches, results)

    results = rerank_with_awareness(results, query)
    return results[:limit]


def ask_code(
    question: str,
    limit: int = 6,
    analysis_id: str | None = None,
) -> tuple[str, list[AskSource], list[AskWarning]]:
    vector_store = VectorStoreService()
    results = vector_store.search(query=question, limit=limit, analysis_id=analysis_id)

    entities = parse_question_entities(question)
    if analysis_id and entities["requested_symbols"]:
        symbol_matches = vector_store.find_chunks_by_symbol_names(
            analysis_id=analysis_id,
            symbol_names=entities["requested_symbols"],
            limit=limit,
        )
        results = _merge_dedup(symbol_matches, results)

    results = rerank_with_awareness(results, question)
    results = results[:limit]

    global_context = load_schema_context(analysis_id)
    had_schema_context = global_context is not None
    report_context = load_report_context(analysis_id) or ""

    context_str = ""
    context_parts = []

    if global_context:
        context_parts.append(f"[GLOBAL PROJECT CONTEXT]\n{global_context}")

    profile_context = load_profile_context(analysis_id)
    if profile_context:
        context_parts.append(f"[REPOSITORY PROFILE]\n{profile_context}")

    if report_context:
        context_parts.append(f"[REPORT SUMMARY]\n{report_context[:1000]}")

    if results:
        context_parts.append(_format_sources_for_prompt(results))
    else:
        context_parts.append("[No code sources retrieved]")

    context_str = "\n\n".join(context_parts)

    mentioned_files = entities["requested_files"]
    file_hints_parts = []
    if mentioned_files:
        file_hints_parts.append("## File Hints")
        for mf in mentioned_files:
            norm = mf.replace("\\", "/").lower()
            matching = [r for r in results if norm in r.get("path", "").lower()]
            if matching:
                file_hints_parts.append(f"- {mf}: {len(matching)} chunk(s) available")
            else:
                file_hints_parts.append(f"- {mf}: WARNING — no chunks found for this file")
    else:
        file_hints_parts.append("## File Hints\nNo specific file references detected in question.")

    file_hints_str = "\n".join(file_hints_parts)

    prompt = QA_PROMPT.format(
        question=question,
        global_context=global_context or "No project schema available.",
        context=context_str,
        file_hints=file_hints_str,
    )
    llm = build_chat_model()
    response = llm.invoke(prompt)

    sources = _build_sources(results)
    warnings = _detect_warnings(question, results, had_schema_context)

    return str(response.content), sources, warnings