from app.services.repo_reader import clone_repo_to_temp, get_repo_name
from app.state import CodeResearchState

# Keep temporary directories alive during current process execution.
_TEMP_DIRS = []


def clone_repo_node(state: CodeResearchState) -> CodeResearchState:
    temp_dir, repo_path = clone_repo_to_temp(state["repo_url"])
    _TEMP_DIRS.append(temp_dir)
    return {
        **state,
        "repo_path": repo_path,
        "repo_name": get_repo_name(state["repo_url"]),
        "status": "repo_cloned",
    }
