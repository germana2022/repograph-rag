import argparse
import json
from app.graph import analyze_repository


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze and index a GitHub repository with LangGraph.")
    parser.add_argument("repo_url", help="GitHub repository URL")
    args = parser.parse_args()

    result = analyze_repository(args.repo_url)
    print(json.dumps({
        "analysis_id": result.get("analysis_id"),
        "status": result.get("status"),
        "indexed_count": result.get("indexed_count", 0),
        "output_dir": result.get("output_dir"),
        "project_schema": result.get("project_schema", {}),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
