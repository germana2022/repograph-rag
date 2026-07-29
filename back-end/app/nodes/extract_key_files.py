from app.services.repo_reader import extract_key_files
from app.state import CodeResearchState


def extract_key_files_node(state: CodeResearchState) -> CodeResearchState:
    repo_path = state.get("repo_path")
    if not repo_path:
        raise ValueError("repo_path is required before extracting key files.")
    files = extract_key_files(repo_path)
    return {**state, "extracted_files": files, "status": "key_files_extracted"}
