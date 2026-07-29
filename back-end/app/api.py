import json
import os
import shutil
import tempfile
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from qdrant_client.models import FieldCondition, Filter, MatchValue

from app.config import get_settings
from app.graph import analyze_repository
from app.qa import ask_code as _ask_code, search_code
from app.repository_index import get_all as _index_get_all, get_by_id as _index_get_by_id, register as _index_register, remove as _index_remove
from app.schemas import (
    AnalyzeFromPathRequest,
    AnalyzeFromPathResponse,
    AnalyzeRepositoryRequest,
    AnalyzeRepositoryResponse,
    AskRequest,
    AskResponse,
    ChunkInfo,
    ChunksListResponse,
    DeleteResponse,
    FileInfo,
    FilesListResponse,
    HealthResponse,
    RepositoryListResponse,
    RepositoryListItem,
    SearchRequest,
    SearchResponse,
    SearchResult,
)
from app.services.source_classifier import classify_source_type as _classify_source_type
from app.services.vector_store import VectorStoreService

app = FastAPI(
    title="Code Research Graph API",
    description=(
        "LangGraph + DeepSeek-compatible chat endpoint + FastEmbed local + Qdrant. "
        "Analyze a GitHub repository, index code chunks and ask questions over the indexed code."
    ),
    version="2.4.1",
)

# ── CORS ──
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

ANALYSES: dict[str, dict] = {}


# ── Health ──

@app.get("/health", tags=["system"])
@app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
def health() -> dict[str, str]:
    settings = get_settings()
    qdrant_status = "ok"
    try:
        VectorStoreService().client.get_collections()
    except Exception:
        qdrant_status = "unavailable"
    return {
        "status": "ok",
        "app": "Code Research Graph API",
        "version": "2.4.1",
        "qdrant": qdrant_status,
        "embedding_provider": settings.embedding_provider,
        "chat_model": settings.chat_model,
    }


# ── List repositories ──

@app.get("/api/v1/repositories", response_model=RepositoryListResponse, tags=["repositories"])
def list_repositories() -> RepositoryListResponse:
    items = _index_get_all()
    return RepositoryListResponse(repositories=[RepositoryListItem(**r) for r in items])


# ── Analyze from GitHub URL ──

@app.post("/api/v1/repositories/analyze", response_model=AnalyzeRepositoryResponse, tags=["repositories"])
def analyze_repository_endpoint(request: AnalyzeRepositoryRequest) -> AnalyzeRepositoryResponse:
    try:
        result = analyze_repository(str(request.repo_url))
        analysis_id = result["analysis_id"]
        ANALYSES[analysis_id] = result

        profile = result.get("repository_profile", {})
        _index_register(
            analysis_id=analysis_id,
            name=result.get("repo_name", str(request.repo_url).split("/")[-1].removesuffix(".git")),
            profile_type=profile.get("profile_type", "unknown"),
            repo_url=str(request.repo_url),
            chunks_count=result.get("indexed_count", 0),
        )

        return AnalyzeRepositoryResponse(
            analysis_id=analysis_id,
            status=result.get("status", "completed"),
            repo_url=result["repo_url"],
            project_schema=result.get("project_schema", {}),
            indexed_count=result.get("indexed_count", 0),
            output_dir=result.get("output_dir", ""),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── Analyze from local path (for demo) ──

@app.post("/api/v1/repositories/analyze-path", response_model=AnalyzeFromPathResponse, tags=["repositories"])
def analyze_from_path(request: AnalyzeFromPathRequest) -> AnalyzeFromPathResponse:
    if not request.repo_path:
        raise HTTPException(status_code=400, detail="repo_path is required")

    repo_path = Path(request.repo_path)
    if not repo_path.exists() or not repo_path.is_dir():
        raise HTTPException(status_code=400, detail=f"Path does not exist or is not a directory: {repo_path}")

    analysis_id = uuid.uuid4().hex[:12]

    try:
        # Copy to a temp dir to avoid modifying original
        temp_dir = tempfile.mkdtemp(prefix="code-research-demo-")
        dest = Path(temp_dir) / request.name
        shutil.copytree(str(repo_path), str(dest), ignore=_shutil_ignore)

        from app.services.repo_reader import build_directory_tree, extract_key_files

        detected_stack, project_type = [], "unknown"

        # Read extracted files
        tree = build_directory_tree(str(dest))
        files = extract_key_files(str(dest))

        # Map repo_name to state for analysis
        initial_state: dict[str, Any] = {
            "repo_url": f"file://{dest}",
            "analysis_id": analysis_id,
            "repo_path": str(dest),
            "repo_name": request.name,
            "directory_tree": tree,
            "extracted_files": files,
            "detected_stack": detected_stack,
            "project_type": project_type,
            "status": "started",
            "errors": [],
        }

        # Run profile detection
        from app.services.repository_profile_service import RepositoryProfileService
        profile = RepositoryProfileService().detect(
            extracted_files=files,
            directory_tree=tree,
        )
        initial_state["repository_profile"] = profile.model_dump()
        initial_state["project_type"] = profile.profile_type
        initial_state["detected_stack"] = profile.detected_frameworks

        # Chunk and ingest
        from app.services.chunking_service import ChunkingService
        chunking = ChunkingService()
        chunks = chunking.chunk_files(
            extracted_files=files,
            analysis_id=analysis_id,
            repo_url=f"file://{dest}",
            repo_name=request.name,
        )

        vector_store = VectorStoreService()
        indexed_count = vector_store.upsert_chunks(chunks)
        initial_state["chunks"] = chunks
        initial_state["indexed_count"] = indexed_count
        initial_state["status"] = "completed"
        initial_state["output_dir"] = ""

        # Save artifacts
        from app.nodes.save_artifacts import save_artifacts_node
        result_state = save_artifacts_node(initial_state)

        ANALYSES[analysis_id] = result_state

        # Register in repository index
        _index_register(
            analysis_id=analysis_id,
            name=request.name,
            profile_type=profile.profile_type,
            source_path=str(repo_path),
            chunks_count=indexed_count,
        )

        return AnalyzeFromPathResponse(
            analysis_id=analysis_id,
            name=request.name,
            status="completed",
            repository_profile=profile.model_dump(),
            chunks_count=indexed_count,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── Delete repository ──

@app.delete("/api/v1/repositories/{analysis_id}", response_model=DeleteResponse, tags=["repositories"])
def delete_repository(analysis_id: str) -> DeleteResponse:
    # Remove from index
    deleted = _index_remove(analysis_id)

    # Remove from in-memory cache
    ANALYSES.pop(analysis_id, None)

    # Delete Qdrant points
    vector_store = VectorStoreService()
    vector_store.delete_by_analysis(analysis_id)

    # Remove output artifacts
    settings = get_settings()
    output_root = Path(settings.output_dir)
    if output_root.exists():
        for child in output_root.iterdir():
            if child.is_dir() and analysis_id in child.name:
                shutil.rmtree(str(child), ignore_errors=True)

    return DeleteResponse(success=True, analysis_id=analysis_id, deleted=deleted)


# ── Get analysis ──

@app.get("/api/v1/repositories/{analysis_id}", tags=["repositories"])
def get_analysis(analysis_id: str) -> dict:
    if analysis_id not in ANALYSES:
        raise HTTPException(status_code=404, detail="analysis_id not found in current API memory")
    result = ANALYSES[analysis_id]
    return {
        "analysis_id": analysis_id,
        "repo_url": result.get("repo_url"),
        "status": result.get("status"),
        "project_schema": result.get("project_schema"),
        "repository_profile": result.get("repository_profile"),
        "indexed_count": result.get("indexed_count", 0),
        "output_dir": result.get("output_dir"),
    }


# ── Profile ──

@app.get("/api/v1/repositories/{analysis_id}/profile", tags=["repositories"])
def get_repository_profile(analysis_id: str) -> dict:
    if analysis_id not in ANALYSES:
        raise HTTPException(status_code=404, detail="analysis_id not found in current API memory")
    result = ANALYSES[analysis_id]
    profile = result.get("repository_profile")
    if not profile:
        raise HTTPException(status_code=404, detail="No repository profile available for this analysis.")
    return {
        "analysis_id": analysis_id,
        "repository_profile": profile,
    }


# ── Chunks ──

@app.get("/api/v1/repositories/{analysis_id}/chunks", response_model=ChunksListResponse, tags=["repositories"])
def list_chunks(
    analysis_id: str,
    limit: int = Query(default=100, ge=1, le=1000, description="Máximo de chunks a devolver."),
    offset: int = Query(default=0, ge=0, description="Desplazamiento para paginación."),
) -> ChunksListResponse:
    try:
        vs = VectorStoreService()
        all_chunks = vs.list_chunks_by_analysis(analysis_id=analysis_id, limit=limit, offset=offset)
        chunk_infos = [
            ChunkInfo(
                chunk_id=c["chunk_id"],
                file_path=c["path"],
                chunk_index=c["chunk_index"],
                source_type=c.get("source_type", "unknown"),
                language=c.get("language"),
                symbol_name=c.get("symbol_name"),
                symbol_type=c.get("symbol_type"),
                start_line=c.get("start_line"),
                end_line=c.get("end_line"),
                content_preview=c.get("content", "")[:200],
                content_length=len(c.get("content", "")),
            )
            for c in all_chunks
        ]
        return ChunksListResponse(analysis_id=analysis_id, count=len(chunk_infos), chunks=chunk_infos)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── Files ──

@app.get("/api/v1/repositories/{analysis_id}/files", response_model=FilesListResponse, tags=["repositories"])
def list_files(analysis_id: str) -> FilesListResponse:
    try:
        vs = VectorStoreService()
        all_chunks = vs.list_chunks_by_analysis(analysis_id=analysis_id, limit=5000)
        file_data: dict[str, dict] = {}
        for c in all_chunks:
            path = c["path"]
            if path not in file_data:
                file_data[path] = {"count": 0, "langs": set(), "symbols": set()}
            file_data[path]["count"] += 1
            if c.get("language"):
                file_data[path]["langs"].add(c["language"])
            if c.get("symbol_name"):
                file_data[path]["symbols"].add(c["symbol_name"])
        files = [
            FileInfo(
                file_path=path,
                chunks_count=info["count"],
                languages=sorted(info["langs"]),
                symbols_count=len(info["symbols"]),
            )
            for path, info in sorted(file_data.items())
        ]
        return FilesListResponse(analysis_id=analysis_id, count=len(files), files=files)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── Search ──

@app.post("/api/v1/search", response_model=SearchResponse, tags=["rag"])
def search_endpoint(request: SearchRequest) -> SearchResponse:
    try:
        raw_results = search_code(query=request.query, limit=request.limit, analysis_id=request.analysis_id)
        enriched = []
        for item in raw_results:
            path = item.get("path", "")
            content = item.get("content", "")
            enriched.append(
                SearchResult(
                    score=item.get("score", 0.0),
                    reranked_score=item.get("reranked_score"),
                    match_reason=item.get("match_reason", "semantic_match"),
                    path=path,
                    chunk_id=item.get("chunk_id", ""),
                    chunk_index=item.get("chunk_index", 0),
                    source_type=item.get("source_type", _classify_source_type(path)),
                    language=item.get("language"),
                    symbol_name=item.get("symbol_name"),
                    symbol_type=item.get("symbol_type"),
                    start_line=item.get("start_line"),
                    end_line=item.get("end_line"),
                    content=content,
                    content_preview=content[:300],
                    metadata=item.get("metadata", {}),
                )
            )
        return SearchResponse(query=request.query, results_count=len(enriched), results=enriched)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── Ask ──

@app.post("/api/v1/ask", response_model=AskResponse, tags=["rag"])
def ask_endpoint(request: AskRequest) -> AskResponse:
    try:
        answer, sources, warnings = _ask_code(question=request.question, limit=request.limit, analysis_id=request.analysis_id)
        return AskResponse(question=request.question, analysis_id=request.analysis_id, answer=answer, sources=sources, warnings=warnings)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── Shutil ignore helper ──

def _shutil_ignore(d: str, contents: list[str]) -> list[str]:
    excluded = {".git", "node_modules", ".next", "dist", "build", ".venv", "venv", "__pycache__",
                ".pytest_cache", ".mypy_cache", ".ruff_cache", "coverage", "target", "bin", "obj",
                ".dart_tool", ".gradle", ".idea", ".vscode", ".env", ".env.local"}
    return [c for c in contents if c in excluded]
