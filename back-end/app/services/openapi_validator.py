"""Optional OpenAPI validation against detected code routes."""

import re
from pathlib import Path
from typing import Any


def _parse_openapi_paths(content: str) -> list[str]:
    try:
        import yaml
        data = yaml.safe_load(content)
        if not isinstance(data, dict):
            return []
        return sorted(data.get("paths", {}).keys())
    except Exception:
        return []


def _detect_routes_from_code(extracted_files: dict[str, str]) -> list[str]:
    routes: set[str] = set()
    for path, content in extracted_files.items():
        if path.endswith(".py"):
            matches = re.findall(r'@\w+\.(?:get|post|put|delete|patch)\s*\(\s*["\']([^"\']+)["\']', content)
            routes.update(matches)
            matches = re.findall(r'app\.(?:get|post|put|delete|patch)\s*\(\s*["\']([^"\']+)["\']', content)
            routes.update(matches)
    return sorted(routes)


def validate_openapi(extracted_files: dict[str, str]) -> dict[str, Any]:
    """Validate openapi.yaml/openapi.yml if present.

    Returns a dict with:
        - detected: bool
        - openapi_path: str | None
        - declared_paths: list[str]
        - code_routes: list[str]
        - warnings: list[str]
    """
    result: dict[str, Any] = {
        "detected": False,
        "openapi_path": None,
        "declared_paths": [],
        "code_routes": [],
        "warnings": [],
    }

    openapi_path = None
    for fname in ("openapi.yaml", "openapi.yml", "openapi.json"):
        for path in extracted_files:
            if Path(path).name == fname:
                openapi_path = path
                break
        if openapi_path:
            break

    if not openapi_path:
        return result

    result["detected"] = True
    result["openapi_path"] = openapi_path

    content = extracted_files.get(openapi_path, "")
    declared_paths = _parse_openapi_paths(content)
    result["declared_paths"] = declared_paths

    code_routes = _detect_routes_from_code(extracted_files)
    result["code_routes"] = code_routes

    if declared_paths and code_routes:
        for route in code_routes:
            if route not in declared_paths:
                normalized = re.sub(r"\{[^}]+\}", "{param}", route)
                declared_normalized = {re.sub(r"\{[^}]+\}", "{param}", p) for p in declared_paths}
                if normalized not in declared_normalized:
                    result["warnings"].append(
                        f"Code route `{route}` not found in OpenAPI spec."  # noqa: E501
                    )

        declared_set = set(declared_paths)
        code_set = set(code_routes)
        param_mismatches = []
        for d in declared_set:
            d_params = set(re.findall(r"\{([^}]+)\}", d))
            for c in code_set:
                c_params = set(re.findall(r"\{([^}]+)\}", c))
                base_d = re.sub(r"\{[^}]+\}", "{}", d)
                base_c = re.sub(r"\{[^}]+\}", "{}", c)
                if base_d == base_c and d_params != c_params:
                    param_mismatches.append(
                        f"Path parameter naming may differ: `{d}` vs `{c}`"
                    )
        result["warnings"].extend(param_mismatches[:5])

    if not declared_paths:
        result["warnings"].append("OpenAPI file detected but no paths could be parsed.")

    return result
