from app.services.source_classifier import classify_source_type


class TestClassifySourceType:
    def test_code_py(self) -> None:
        assert classify_source_type("src/main.py") == "code"

    def test_code_ts(self) -> None:
        assert classify_source_type("src/app.ts") == "code"

    def test_code_js(self) -> None:
        assert classify_source_type("src/index.js") == "code"

    def test_test_py_in_tests_dir(self) -> None:
        assert classify_source_type("tests/test_api.py") == "test"

    def test_test_py_in_nested_tests(self) -> None:
        assert classify_source_type("app/tests/test_views.py") == "test"

    def test_doc_md_in_docs_dir(self) -> None:
        assert classify_source_type("docs/readme.md") == "doc"

    def test_doc_yaml_in_docs(self) -> None:
        assert classify_source_type("docs/openapi.yaml") == "doc"

    def test_config_yaml(self) -> None:
        assert classify_source_type("config.yaml") == "config"

    def test_config_json(self) -> None:
        assert classify_source_type("package.json") == "config"

    def test_config_dockerfile(self) -> None:
        assert classify_source_type("Dockerfile") == "config"

    def test_config_docker_compose(self) -> None:
        assert classify_source_type("docker-compose.yml") == "config"

    def test_schema_detected(self) -> None:
        assert classify_source_type("PROJECT_SCHEMA.json") == "schema"

    def test_report_detected(self) -> None:
        assert classify_source_type("PROJECT_REPORT.md") == "report"

    def test_empty_path(self) -> None:
        assert classify_source_type("") == "unknown"

    def test_unknown_extension(self) -> None:
        assert classify_source_type("file.xyz") == "unknown"

    def test_windows_path_separator(self) -> None:
        assert classify_source_type("src\\main.py") == "code"
        assert classify_source_type("tests\\test_api.py") == "test"

    def test_test_prefix_filename(self) -> None:
        """Files with test_ prefix should be classified as test even outside tests/ dir."""
        assert classify_source_type("src/test_helpers.py") == "test"
        assert classify_source_type("lib/test_runner.py") == "test"

    def test_suffix_test_filename(self) -> None:
        """Files with _test suffix should be classified as test."""
        assert classify_source_type("src/api_test.py") == "test"
        assert classify_source_type("lib/unit_test.py") == "test"

    def test_spec_dot_filename(self) -> None:
        """Files with .spec. in name should be classified as test."""
        assert classify_source_type("src/component.spec.ts") == "test"
        assert classify_source_type("tests/app.spec.js") == "test"

    def test_markdown_is_doc(self) -> None:
        assert classify_source_type("CHANGELOG.md") == "doc"
        assert classify_source_type("CONTRIBUTING.md") == "doc"
