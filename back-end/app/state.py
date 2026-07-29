from typing import NotRequired, TypedDict, Any


class CodeResearchState(TypedDict):
    """State passed between LangGraph nodes."""

    repo_url: str
    analysis_id: NotRequired[str]
    repo_path: NotRequired[str]
    repo_name: NotRequired[str]
    directory_tree: NotRequired[str]
    extracted_files: NotRequired[dict[str, str]]
    detected_stack: NotRequired[list[str]]
    project_type: NotRequired[str]
    repository_profile: NotRequired[dict[str, Any]]
    project_schema: NotRequired[dict[str, Any]]
    chunks: NotRequired[list[dict[str, Any]]]
    indexed_count: NotRequired[int]
    output_dir: NotRequired[str]
    status: NotRequired[str]
    errors: NotRequired[list[str]]
