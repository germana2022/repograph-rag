from app.services.stack_detector import detect_stack


class TestDetectStack:
    def test_python_detected(self) -> None:
        stack, ptype = detect_stack({"main.py": "print('hi')"})
        assert "Python" in stack

    def test_fastapi_detected(self) -> None:
        stack, ptype = detect_stack({
            "requirements.txt": "fastapi==0.115.6",
            "main.py": "from fastapi import FastAPI",
        })
        assert "FastAPI" in stack

    def test_node_detected(self) -> None:
        stack, ptype = detect_stack({"package.json": '{"name": "test"}'})
        assert "Node.js / JavaScript / TypeScript" in stack

    def test_react_detected(self) -> None:
        stack, ptype = detect_stack({"package.json": '{"name": "test", "dependencies": {"react": "^18"}}'})
        assert "React" in stack

    def test_docker_detected(self) -> None:
        stack, ptype = detect_stack({"Dockerfile": "FROM python:3.10"})
        assert "Docker" in stack

    def test_empty_files(self) -> None:
        stack, ptype = detect_stack({})
        assert stack == []
        assert ptype == "No determinado"

    def test_multiple_stacks(self) -> None:
        files = {
            "package.json": '{"name": "test", "dependencies": {"react": "^18"}}',
            "Dockerfile": "FROM node:18",
        }
        stack, ptype = detect_stack(files)
        assert "Node.js / JavaScript / TypeScript" in stack
        assert "React" in stack
        assert "Docker" in stack

    def test_no_duplicates(self) -> None:
        stack, _ = detect_stack({
            "main.py": "print('hi')",
            "requirements.txt": "fastapi==0.115.6",
        })
        assert stack.count("Python") == 1
