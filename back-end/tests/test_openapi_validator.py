from app.services.openapi_validator import validate_openapi


class TestValidateOpenAPI:
    def test_no_openapi_file(self) -> None:
        result = validate_openapi({"main.py": "print('hi')"})
        assert result["detected"] is False
        assert result["warnings"] == []

    def test_openapi_json_detected(self) -> None:
        files = {
            "openapi.json": '{"openapi":"3.0.0","paths":{"/users":{"get":{"summary":"List users"}}}}',
        }
        result = validate_openapi(files)
        assert result["detected"] is True
        assert "/users" in result["declared_paths"]

    def test_openapi_yaml_detected(self) -> None:
        yaml_content = """
openapi: "3.0.0"
info:
  title: Test API
paths:
  /users:
    get:
      summary: List users
  /items/{id}:
    get:
      summary: Get item
"""
        files = {"docs/openapi.yaml": yaml_content}
        result = validate_openapi(files)
        assert result["detected"] is True
        assert result["openapi_path"] == "docs/openapi.yaml"
        assert "/users" in result["declared_paths"]
        assert "/items/{id}" in result["declared_paths"]

    def test_yml_variant_detected(self) -> None:
        files = {"openapi.yml": "openapi: 3.0.0\npaths:\n  /api/test:\n    get:\n      summary: Test"}
        result = validate_openapi(files)
        assert result["detected"] is True
        assert "/api/test" in result["declared_paths"]

    def test_code_routes_detected(self) -> None:
        files = {
            "openapi.yaml": "openapi: 3.0.0\npaths:\n  /users:\n    get:\n      summary: List users",
            "routes.py": """
@app.get("/users")
def list_users(): pass

@app.post("/items")
def create_item(): pass
""",
        }
        result = validate_openapi(files)
        assert result["detected"] is True
        assert "/users" in result["declared_paths"]
        assert "/users" in result["code_routes"]
        assert "/items" in result["code_routes"]

    def test_warning_on_mismatch(self) -> None:
        files = {
            "openapi.yaml": "openapi: 3.0.0\npaths:\n  /users:\n    get:\n      summary: List users",
            "routes.py": """
@app.get("/users")
def list(): pass

@app.get("/items")
def list_items(): pass
""",
        }
        result = validate_openapi(files)
        warnings = result["warnings"]
        assert any("/items" in w for w in warnings)

    def test_unparseable_yaml(self) -> None:
        files = {"openapi.yaml": "invalid: [yaml: broken"}
        result = validate_openapi(files)
        assert result["detected"] is True
        assert result["declared_paths"] == []

    def test_malformed_yaml_no_paths_warning(self) -> None:
        files = {"openapi.yaml": "openapi: 3.0.0\ninfo:\n  title: Test"}
        result = validate_openapi(files)
        assert result["detected"] is True
        assert "could not be parsed" in result["warnings"][0] or "no paths" in result["warnings"][0]

    def test_router_based_routes(self) -> None:
        files = {
            "openapi.yaml": "openapi: 3.0.0\npaths:\n  /api/v1/users:\n    get:\n      summary: Users",
            "router.py": """
router = APIRouter()
@router.get("/api/v1/users")
def get_users(): pass

@router.post("/api/v1/items")
def create_item(): pass
""",
        }
        result = validate_openapi(files)
        assert "/api/v1/users" in result["code_routes"]
        assert "/api/v1/items" in result["code_routes"]

    def test_empty_extracted_files(self) -> None:
        result = validate_openapi({})
        assert result["detected"] is False
