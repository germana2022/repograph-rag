from app.services.repo_reader import validate_github_url
from app.state import CodeResearchState


def validate_repo_url_node(state: CodeResearchState) -> CodeResearchState:
    validate_github_url(state["repo_url"])
    return {**state, "status": "repo_url_validated", "errors": state.get("errors", [])}
