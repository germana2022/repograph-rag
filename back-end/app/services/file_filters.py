from pathlib import Path

EXCLUDED_DIRS = {
    ".git", "node_modules", "dist", "build", ".venv", "venv", "__pycache__",
    ".next", "coverage", "target", "bin", "obj", ".idea", ".vscode", ".pytest_cache",
}

PRIORITY_FILENAMES = {
    "README.md", "readme.md", "package.json", "requirements.txt", "pyproject.toml",
    "Pipfile", "Dockerfile", "docker-compose.yml", "docker-compose.yaml", ".env.example",
    "tsconfig.json", "vite.config.ts", "vite.config.js", "next.config.js", "angular.json",
    "pom.xml", "build.gradle", "settings.gradle", "Program.cs", "Startup.cs", "main.py",
    "app.py", "server.js", "index.js", "main.ts", "main.js",
}

CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".cs", ".java", ".go", ".rs", ".php",
    ".rb", ".kt", ".swift", ".sql", ".yml", ".yaml", ".json", ".toml", ".md",
    ".csproj", ".sln", ".gradle", ".xml",
}


def should_skip_path(path: Path) -> bool:
    return any(part in EXCLUDED_DIRS for part in path.parts)


def is_text_candidate(path: Path) -> bool:
    return path.name in PRIORITY_FILENAMES or path.suffix in CODE_EXTENSIONS


def is_priority_file(path: Path) -> bool:
    return path.name in PRIORITY_FILENAMES or path.suffix in {".csproj", ".sln"}
