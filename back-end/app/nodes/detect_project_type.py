from app.services.stack_detector import detect_stack
from app.state import CodeResearchState


def detect_project_type_node(state: CodeResearchState) -> CodeResearchState:
    stack, project_type = detect_stack(state.get("extracted_files", {}))
    return {**state, "detected_stack": stack, "project_type": project_type, "status": "project_type_detected"}
