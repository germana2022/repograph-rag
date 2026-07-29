from app.services.repository_profile_service import RepositoryProfileService
from app.state import CodeResearchState


def detect_repository_profile_node(state: CodeResearchState) -> CodeResearchState:
    service = RepositoryProfileService()
    profile = service.detect(
        extracted_files=state.get("extracted_files", {}),
        directory_tree=state.get("directory_tree", ""),
    )
    return {
        **state,
        "repository_profile": profile.model_dump(),
        "status": "repository_profile_detected",
    }
