from app.services.repo_reader import build_directory_tree
from app.state import CodeResearchState


def extract_repo_tree_node(state: CodeResearchState) -> CodeResearchState:
    repo_path = state.get("repo_path")
    if not repo_path:
        raise ValueError("repo_path is required before extracting tree.")
    return {**state, "directory_tree": build_directory_tree(repo_path), "status": "tree_extracted"}
