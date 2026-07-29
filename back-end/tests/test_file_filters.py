from pathlib import Path

from app.services.file_filters import (
    CODE_EXTENSIONS,
    PRIORITY_FILENAMES,
    is_priority_file,
    is_text_candidate,
    should_skip_path,
)


class TestShouldSkipPath:
    def test_skip_git(self) -> None:
        assert should_skip_path(Path(".git/config")) is True

    def test_skip_node_modules(self) -> None:
        assert should_skip_path(Path("node_modules/package/index.js")) is True

    def test_skip_pycache(self) -> None:
        assert should_skip_path(Path("app/__pycache__/something.pyc")) is True

    def test_not_skip_src(self) -> None:
        assert should_skip_path(Path("src/main.py")) is False

    def test_not_skip_root_file(self) -> None:
        assert should_skip_path(Path("README.md")) is False


class TestIsTextCandidate:
    def test_priority_filename(self) -> None:
        assert is_text_candidate(Path("README.md")) is True

    def test_code_extension(self) -> None:
        assert is_text_candidate(Path("main.py")) is True

    def test_non_code_extension(self) -> None:
        assert is_text_candidate(Path("image.png")) is False


class TestIsPriorityFile:
    def test_priority_filename(self) -> None:
        assert is_priority_file(Path("requirements.txt")) is True

    def test_csproj_extension(self) -> None:
        assert is_priority_file(Path("project.csproj")) is True

    def test_sln_extension(self) -> None:
        assert is_priority_file(Path("project.sln")) is True

    def test_non_priority(self) -> None:
        assert is_priority_file(Path("some_random_file.xyz")) is False


class TestConstants:
    def test_excluded_dirs_contain_expected(self) -> None:
        from app.services.file_filters import EXCLUDED_DIRS
        assert ".git" in EXCLUDED_DIRS
        assert "node_modules" in EXCLUDED_DIRS
        assert "__pycache__" in EXCLUDED_DIRS

    def test_priority_filenames_contain_expected(self) -> None:
        assert "README.md" in PRIORITY_FILENAMES
        assert "package.json" in PRIORITY_FILENAMES

    def test_code_extensions_contain_expected(self) -> None:
        assert ".py" in CODE_EXTENSIONS
        assert ".js" in CODE_EXTENSIONS
