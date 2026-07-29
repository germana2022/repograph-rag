from app.services.chunking_service import ChunkingService
from app.state import CodeResearchState


def chunk_code_node(state: CodeResearchState) -> CodeResearchState:
    analysis_id = state.get("analysis_id")
    repo_name = state.get("repo_name", "unknown-repo")
    if not analysis_id:
        raise ValueError("analysis_id is required before chunking.")
    service = ChunkingService()
    chunks = service.chunk_files(
        extracted_files=state.get("extracted_files", {}),
        analysis_id=analysis_id,
        repo_url=state["repo_url"],
        repo_name=repo_name,
    )
    return {**state, "chunks": chunks, "status": "code_chunked"}
