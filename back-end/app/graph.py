from uuid import uuid4
from langgraph.graph import END, START, StateGraph

from app.nodes.chunk_code import chunk_code_node
from app.nodes.clone_repo import clone_repo_node
from app.nodes.detect_project_type import detect_project_type_node
from app.nodes.detect_repository_profile import detect_repository_profile_node
from app.nodes.extract_key_files import extract_key_files_node
from app.nodes.extract_repo_tree import extract_repo_tree_node
from app.nodes.generate_project_schema import generate_project_schema_node
from app.nodes.index_chunks import index_chunks_node
from app.nodes.save_artifacts import save_artifacts_node
from app.nodes.validate_repo_url import validate_repo_url_node
from app.state import CodeResearchState


def build_graph():
    graph = StateGraph(CodeResearchState)

    graph.add_node("validate_repo_url", validate_repo_url_node)
    graph.add_node("clone_repo", clone_repo_node)
    graph.add_node("extract_repo_tree", extract_repo_tree_node)
    graph.add_node("extract_key_files", extract_key_files_node)
    graph.add_node("detect_repository_profile", detect_repository_profile_node)
    graph.add_node("detect_project_type", detect_project_type_node)
    graph.add_node("generate_project_schema", generate_project_schema_node)
    graph.add_node("chunk_code", chunk_code_node)
    graph.add_node("index_chunks", index_chunks_node)
    graph.add_node("save_artifacts", save_artifacts_node)

    graph.add_edge(START, "validate_repo_url")
    graph.add_edge("validate_repo_url", "clone_repo")
    graph.add_edge("clone_repo", "extract_repo_tree")
    graph.add_edge("extract_repo_tree", "extract_key_files")
    graph.add_edge("extract_key_files", "detect_repository_profile")
    graph.add_edge("detect_repository_profile", "detect_project_type")
    graph.add_edge("detect_project_type", "generate_project_schema")
    graph.add_edge("generate_project_schema", "chunk_code")
    graph.add_edge("chunk_code", "index_chunks")
    graph.add_edge("index_chunks", "save_artifacts")
    graph.add_edge("save_artifacts", END)

    return graph.compile()


def analyze_repository(repo_url: str) -> CodeResearchState:
    app = build_graph()
    initial_state: CodeResearchState = {
        "repo_url": repo_url,
        "analysis_id": uuid4().hex[:12],
        "status": "started",
        "errors": [],
    }
    return app.invoke(initial_state)
