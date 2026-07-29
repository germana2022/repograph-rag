"""Tests for file_router — entity extraction, matching, and reranking.

Uses ONLY artificial/generic names — no real repo names, no hardcoded challenges.
"""

from app.services.file_router import (
    _classify_path_match,
    _classify_symbol_match,
    _is_filename_token,
    _looks_like_code_symbol,
    detect_file_references,
    detect_symbol_references,
    parse_question_entities,
    rerank_with_awareness,
)


# ── Entity extraction: files ──


class TestParseQuestionEntitiesFiles:
    def test_py_file(self) -> None:
        entities = parse_question_entities("Revisa main.py")
        assert entities["requested_files"] == ["main.py"]
        assert "main.py" not in entities["requested_symbols"]

    def test_yaml_file(self) -> None:
        entities = parse_question_entities("Qué dice openapi.yaml")
        assert entities["requested_files"] == ["openapi.yaml"]
        assert not entities["requested_symbols"]

    def test_ts_path(self) -> None:
        entities = parse_question_entities("Analiza src/app/api/users/route.ts")
        assert "src/app/api/users/route.ts" in entities["requested_files"]
        assert not entities["requested_symbols"]

    def test_dotnet_file(self) -> None:
        entities = parse_question_entities("Revisa Program.cs")
        assert "Program.cs" in entities["requested_files"]
        assert "Program" not in entities["requested_symbols"]

    def test_prisma_file(self) -> None:
        entities = parse_question_entities("Revisa schema.prisma")
        assert entities["requested_files"] == ["schema.prisma"]
        assert not entities["requested_symbols"]

    def test_dockerfile_well_known(self) -> None:
        entities = parse_question_entities("Qué hace Dockerfile")
        assert "Dockerfile" in entities["requested_files"]
        assert "Dockerfile" not in entities["requested_symbols"]
        assert not entities["requested_symbols"]

    def test_package_json(self) -> None:
        entities = parse_question_entities("Revisa package.json")
        assert entities["requested_files"] == ["package.json"]
        assert not entities["requested_symbols"]

    def test_readme(self) -> None:
        entities = parse_question_entities("Léeme README")
        assert "README" in entities["requested_files"]

    def test_multiple_files(self) -> None:
        entities = parse_question_entities("Compara main.py y openapi.yaml")
        assert "main.py" in entities["requested_files"]
        assert "openapi.yaml" in entities["requested_files"]

    def test_legacy_detect_file_references(self) -> None:
        assert detect_file_references("Revisa main.py") == ["main.py"]


# ── Entity extraction: symbols ──


class TestParseQuestionEntitiesSymbols:
    def test_pascal_case(self) -> None:
        entities = parse_question_entities("Explica SampleFunction")
        assert "SampleFunction" in entities["requested_symbols"]
        assert not entities["requested_files"]

    def test_snake_case(self) -> None:
        entities = parse_question_entities("Qué hace sample_function")
        assert "sample_function" in entities["requested_symbols"]

    def test_camel_case(self) -> None:
        entities = parse_question_entities("Explica getUserById()")
        assert "getUserById" in entities["requested_symbols"]

    def test_pascal_case_alt(self) -> None:
        entities = parse_question_entities("Dónde está DashboardScreen")
        assert "DashboardScreen" in entities["requested_symbols"]

    def test_dotted_namespace(self) -> None:
        entities = parse_question_entities("Explica ClassName.methodName")
        assert "ClassName.methodName" in entities["requested_symbols"]

    def test_keyword_prefixed_function(self) -> None:
        entities = parse_question_entities("Explain the function calculateTotal")
        assert "calculateTotal" in entities["requested_symbols"]

    def test_backtick_quoted(self) -> None:
        entities = parse_question_entities("Qué hace `UserService`")
        assert "UserService" in entities["requested_symbols"]

    def test_legacy_detect_symbol(self) -> None:
        assert detect_symbol_references("Explain SampleFunction") == ["SampleFunction"]


# ── Entity extraction: mixed ──


class TestParseQuestionEntitiesMixed:
    def test_file_and_symbol(self) -> None:
        entities = parse_question_entities("Revisa src/services/user.service.ts y explica createUser")
        assert any("user.service.ts" in f for f in entities["requested_files"])
        assert "createUser" in entities["requested_symbols"]

    def test_file_not_in_symbols(self) -> None:
        entities = parse_question_entities("Revisa main.py y explica process_data")
        assert "main.py" in entities["requested_files"]
        assert "main.py" not in entities["requested_symbols"]
        assert "process_data" in entities["requested_symbols"]

    def test_no_entities(self) -> None:
        entities = parse_question_entities("Cuál es la arquitectura del proyecto")
        assert not entities["requested_files"]
        assert not entities["requested_symbols"]


# ── Utils ──


class TestLooksLikeCodeSymbol:
    def test_snake_case(self) -> None:
        assert _looks_like_code_symbol("sample_function")
        assert not _looks_like_code_symbol("a")
        assert not _looks_like_code_symbol("ABC")


class TestIsFilenameToken:
    def test_exact_file(self) -> None:
        assert _is_filename_token("main.py", {"main.py"})
        assert not _is_filename_token("SampleFunction", {"main.py"})


class TestClassifyPathMatch:
    def test_exact(self) -> None:
        assert _classify_path_match("src/main.py", "src/main.py") == "explicit_file_path_match"

    def test_filename(self) -> None:
        assert _classify_path_match("src/main.py", "main.py") == "filename_match"

    def test_no_match(self) -> None:
        assert _classify_path_match("src/utils.py", "main.py") is None


class TestClassifySymbolMatch:
    def test_exact_match(self) -> None:
        reason, boost = _classify_symbol_match("SampleFunction", ["SampleFunction"])
        assert reason == "symbol_name_exact_match"
        assert boost == 1.0

    def test_partial_match(self) -> None:
        reason, boost = _classify_symbol_match("test_SampleFunction", ["SampleFunction"])
        assert reason == "symbol_name_partial_match"


# ── Reranking ──


class TestRerankWithAwareness:
    def test_symbol_exact_match_boosted(self) -> None:
        results = [
            {"path": "src/utils.py", "score": 0.9, "symbol_name": "helper", "symbol_type": "function", "source_type": "code"},
            {"path": "src/lib.py", "score": 0.7, "symbol_name": "SampleFunction", "symbol_type": "function", "source_type": "code"},
        ]
        reranked = rerank_with_awareness(results, "Explain SampleFunction")
        assert reranked[0]["symbol_name"] == "SampleFunction"
        assert reranked[0]["match_reason"] == "symbol_name_exact_match"

    def test_file_path_does_not_beat_symbol_exact(self) -> None:
        results = [
            {"path": "src/main.py", "score": 0.9, "symbol_name": None, "source_type": "code"},
            {"path": "src/lib.py", "score": 0.6, "symbol_name": "SampleFunction", "symbol_type": "function", "source_type": "code"},
        ]
        reranked = rerank_with_awareness(results, "Explain SampleFunction in src/main.py")
        assert reranked[0]["symbol_name"] == "SampleFunction"

    def test_semantic_fallback(self) -> None:
        results = [
            {"path": "src/a.py", "score": 0.8, "symbol_name": None, "source_type": "code"},
            {"path": "src/b.py", "score": 0.6, "symbol_name": None, "source_type": "code"},
        ]
        reranked = rerank_with_awareness(results, "generic question")
        assert reranked[0]["match_reason"] == "semantic_match"

    def test_empty_results(self) -> None:
        assert rerank_with_awareness([], "test") == []
