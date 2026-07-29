from pathlib import Path

import pytest

from app.services.repo_reader import _build_tree_lines, build_directory_tree


def _make_tree(base: Path, structure: dict) -> None:
    for name, content in structure.items():
        path = base / name
        if isinstance(content, dict):
            path.mkdir(parents=True, exist_ok=True)
            _make_tree(path, content)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content or "", encoding="utf-8")


class TestBuildDirectoryTree:
    def test_flat_structure(self, tmp_path: Path) -> None:
        _make_tree(tmp_path / "myrepo", {
            "README.md": "# Hi",
            "main.py": "print('hello')",
        })
        tree = build_directory_tree(str(tmp_path / "myrepo"))
        lines = tree.splitlines()
        assert lines[0] == "myrepo/"
        assert "README.md" in tree
        assert "main.py" in tree
        assert "├──" in lines[1]
        assert "└──" in lines[2]

    def test_nested_structure(self, tmp_path: Path) -> None:
        _make_tree(tmp_path / "myrepo", {
            "src": {
                "main.py": "print('hi')",
                "utils.py": "def util(): pass",
                "docs": {
                    "readme.md": "# Docs",
                },
            },
            "tests": {
                "test_main.py": "def test(): pass",
            },
        })
        tree = build_directory_tree(str(tmp_path / "myrepo"))
        lines = tree.splitlines()
        assert lines[0] == "myrepo/"
        assert "├── src/" in lines[1]
        assert "│   ├── main.py" in lines[2]
        assert "│   ├── utils.py" in lines[3]
        assert "│   └── docs/" in lines[4]
        assert "│       └── readme.md" in lines[5]
        assert "└── tests/" in lines[6]
        assert "    └── test_main.py" in lines[7]

    def test_excluded_dirs_are_skipped(self, tmp_path: Path) -> None:
        _make_tree(tmp_path / "myrepo", {
            "src": {"main.py": "print('hi')"},
            "node_modules": {"some_package": {"index.js": ""}},
            ".git": {"HEAD": ""},
        })
        tree = build_directory_tree(str(tmp_path / "myrepo"))
        assert "node_modules" not in tree
        assert ".git" not in tree
        assert "src/" in tree

    def test_max_depth(self, tmp_path: Path) -> None:
        structure: dict = {"a": {}}
        d = structure["a"]
        for i in range(7):
            d[f"level{i}"] = {}
            d = d[f"level{i}"]
        d["file.txt"] = "content"
        _make_tree(tmp_path / "myrepo", structure)
        tree = build_directory_tree(str(tmp_path / "myrepo"), max_entries=400)
        assert "file.txt" not in tree

    def test_max_entries_truncation(self, tmp_path: Path) -> None:
        structure: dict = {}
        for i in range(100):
            structure[f"file{i}.txt"] = f"content{i}"
        _make_tree(tmp_path / "myrepo", structure)
        tree = build_directory_tree(str(tmp_path / "myrepo"), max_entries=5)
        assert "... tree truncated ..." in tree

    def test_single_file(self, tmp_path: Path) -> None:
        _make_tree(tmp_path / "myrepo", {"file.txt": "hello"})
        tree = build_directory_tree(str(tmp_path / "myrepo"))
        lines = tree.splitlines()
        assert lines[0] == "myrepo/"
        assert len(lines) == 2
        assert "└── file.txt" in lines[1]

    def test_deeply_nested_uses_correct_prefixes(self, tmp_path: Path) -> None:
        _make_tree(tmp_path / "myrepo", {
            "a": {
                "b": {
                    "c": {
                        "d": {
                            "e": {
                                "f.txt": "deep",
                            },
                        },
                    },
                },
            },
        })
        tree = build_directory_tree(str(tmp_path / "myrepo"))
        lines = tree.splitlines()
        assert "└── a/" in lines[1]
        assert "    └── b/" in lines[2]
        assert "        └── c/" in lines[3]
        assert "            └── d/" in lines[4]
        assert "                └── e/" in lines[5]
        assert "                    └── f.txt" in lines[6]

    def test_empty_directory(self, tmp_path: Path) -> None:
        _make_tree(tmp_path / "myrepo", {"empty_dir": {}})
        tree = build_directory_tree(str(tmp_path / "myrepo"))
        lines = tree.splitlines()
        assert lines[0] == "myrepo/"
        assert "└── empty_dir/" in lines[1]
        assert len(lines) == 2


class TestBuildTreeLines:
    def test_returns_lines_and_count(self, tmp_path: Path) -> None:
        _make_tree(tmp_path / "r", {"a.txt": "1", "b.txt": "2"})
        lines, count = _build_tree_lines(tmp_path / "r", tmp_path / "r", "", 400, 0)
        assert count == 2
        assert any("a.txt" in l for l in lines)
        assert any("b.txt" in l for l in lines)
