from app.services.vector_store import VectorStoreService
from app.state import CodeResearchState


def index_chunks_node(state: CodeResearchState) -> CodeResearchState:
    vector_store = VectorStoreService()
    indexed_count = vector_store.upsert_chunks(state.get("chunks", []))
    return {**state, "indexed_count": indexed_count, "status": "chunks_indexed"}
