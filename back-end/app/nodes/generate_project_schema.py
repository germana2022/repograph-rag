import json
import re

from app.prompts.project_schema_prompt import PROJECT_SCHEMA_PROMPT
from app.schemas import ProjectSchema
from app.services.llm_factory import build_chat_model
from app.state import CodeResearchState


def generate_project_schema_node(state: CodeResearchState) -> CodeResearchState:
    llm = build_chat_model()
    extracted_files = state.get("extracted_files", {})
    profile = state.get("repository_profile", {})
    profile_summary = f"Repository Profile: {profile.get('profile_type', 'unknown')} (confidence: {profile.get('confidence', 0)})\n"
    profile_summary += f"Languages: {', '.join(profile.get('detected_languages', [])) or 'N/A'}\n"
    profile_summary += f"Frameworks: {', '.join(profile.get('detected_frameworks', [])) or 'N/A'}\n"
    prompt = PROJECT_SCHEMA_PROMPT.format(
        directory_tree=state.get("directory_tree", ""),
        detected_stack=", ".join(state.get("detected_stack", [])) or "No determinado",
        project_type=state.get("project_type", "No determinado"),
        repository_profile=profile_summary,
        extracted_files=json.dumps(extracted_files, ensure_ascii=False, indent=2),
    )
    response = llm.invoke(prompt)
    content = str(response.content)

    json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
    if json_match:
        raw = json_match.group(1)
    else:
        raw = content

    try:
        schema_data = json.loads(raw)
    except json.JSONDecodeError:
        raise ValueError(f"Failed to parse LLM response as JSON:\n{content[:2000]}") from None

    schema = ProjectSchema(**schema_data)
    return {**state, "project_schema": schema.model_dump(), "status": "project_schema_generated"}
