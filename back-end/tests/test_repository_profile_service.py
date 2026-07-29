"""Tests for RepositoryProfileService — enriched detection."""

from app.services.repository_profile_service import RepositoryProfileService


def _files(entries: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in entries.items()}


def _tree(*paths: str) -> str:
    lines = ["repo/"]
    for p in paths:
        depth = p.count("/")
        prefix = "│   " * depth + "├── "
        lines.append(f"{prefix}{p.split('/')[-1]}")
    return "\n".join(lines)


class TestRepositoryProfileService:
    def setup_method(self) -> None:
        self.service = RepositoryProfileService()

    def _detect(self, entries: dict[str, str], *dirs: str):
        return self.service.detect(_files(entries), _tree(*dirs))

    # ── Python library ──
    def test_python_library(self) -> None:
        p = self._detect({
            "requirements.txt": "pytest\nrequests\n",
            "src/example.py": "def helper(): pass\n",
            "tests/test_example.py": "def test_helper(): pass\n",
        }, "src/example.py", "tests/test_example.py")
        assert p.profile_type == "python_library"
        assert "Python" in p.detected_languages
        assert p.confidence >= 0.7
        assert len(p.detection_reasons) > 0

    # ── Python API enriched ──
    def test_python_api_enriched(self) -> None:
        p = self._detect({
            "requirements.txt": "fastapi\nuvicorn\npytest\nsqlalchemy\n",
            "main.py": "from fastapi import FastAPI\napp = FastAPI()\n",
            "tests/test_api.py": "def test(): pass\n",
        }, "main.py", "tests/test_api.py")
        assert p.profile_type == "python_api"
        assert "FastAPI" in p.detected_frameworks
        assert "FastAPI" in p.backend_frameworks
        assert "REST" in p.api_styles
        assert "SQLAlchemy" in p.database_tools
        assert "pytest" in p.test_frameworks
        assert "main.py" in [f.lower() for f in p.important_files]
        assert "src/" in p.important_directories or "tests/" in p.important_directories

    # ── Next.js enriched ──
    def test_nextjs_enriched(self) -> None:
        p = self._detect({
            "package.json": '{"dependencies": {"next": "^14", "react": "^18", "@prisma/client": "^5", "vitest": "^1", "@playwright/test": "^1"}}',
            "next.config.ts": "",
            "src/app/page.tsx": "",
            "src/app/api/users/route.ts": "",
            "prisma/schema.prisma": 'datasource db {\n  provider = "sqlite"\n  url = "file:./dev.db"\n}',
            "vitest.config.ts": "",
            "playwright.config.ts": "",
        }, "next.config.ts", "src/app/page.tsx", "src/app/api/users/route.ts", "prisma/schema.prisma")
        assert p.profile_type == "nextjs_app"
        assert "Next.js" in p.detected_frameworks
        assert "React" in p.detected_frameworks
        assert "Prisma" in p.database_tools
        assert "SQLite" in p.database_tools
        assert "REST" in p.api_styles or "Next.js Route Handlers" in p.api_styles
        assert "Vitest" in p.test_frameworks
        assert "Playwright" in p.test_frameworks
        assert "Next.js" in p.frontend_frameworks
        assert "src/app/api/" in p.important_directories
        assert "prisma/" in p.important_directories

    # ── React app ──
    def test_react_app(self) -> None:
        p = self._detect({
            "package.json": '{"dependencies": {"react": "^18", "react-dom": "^18"}}',
            "vite.config.ts": "",
            "src/App.tsx": "",
        }, "vite.config.ts", "src/App.tsx")
        assert p.profile_type == "react_app"
        assert "React" in p.detected_frameworks

    # ── .NET enriched ──
    def test_dotnet_enriched(self) -> None:
        p = self._detect({
            "App.sln": "",
            "src/App/App.csproj": '<Project><PackageReference Include="Microsoft.AspNetCore" /><PackageReference Include="xunit" /></Project>',
            "src/App/Program.cs": 'app.MapGet("/users", () => "ok");\n',
            "src/App/Controllers/UsersController.cs": "",
            "tests/App.Tests/App.Tests.csproj": "",
        }, "App.sln", "src/App/Program.cs", "src/App/Controllers/UsersController.cs")
        assert p.profile_type == "dotnet_api"
        assert "ASP.NET Core" in p.detected_frameworks
        assert "C#" in p.detected_languages
        assert "REST" in p.api_styles
        assert len(p.detection_reasons) >= 2

    # ── Java Spring enriched ──
    def test_java_spring_enriched(self) -> None:
        p = self._detect({
            "pom.xml": "<dependencies><dependency><artifactId>spring-boot-starter-web</artifactId></dependency><dependency><artifactId>spring-boot-starter-data-jpa</artifactId></dependency><dependency><artifactId>junit</artifactId></dependency></dependencies>",
            "src/main/java/com/example/Application.java": '@SpringBootApplication\npublic class Application {}\n',
            "src/main/java/com/example/UserController.java": '@RestController\npublic class UserController {}\n',
        }, "pom.xml", "src/main/java/com/example/Application.java")
        assert p.profile_type == "java_spring"
        assert "Spring Boot" in p.detected_frameworks
        assert "REST" in p.api_styles or "Spring Controllers" in p.api_styles
        assert "JUnit" in p.test_frameworks
        assert "Hibernate / JPA" in p.database_tools

    # ── Flutter enriched ──
    def test_flutter_enriched(self) -> None:
        p = self._detect({
            "pubspec.yaml": "name: app\ndependencies:\n  flutter:\n    sdk: flutter\ndev_dependencies:\n  flutter_test:\n    sdk: flutter\n",
            "lib/main.dart": 'void main() => runApp(MaterialApp());\n',
            "lib/screens/home_screen.dart": "",
            "test/widget_test.dart": "",
        }, "pubspec.yaml", "lib/main.dart", "lib/screens/home_screen.dart", "test/widget_test.dart")
        assert p.profile_type == "flutter_app"
        assert "Flutter" in p.detected_frameworks
        assert "Flutter" in p.mobile_frameworks
        assert "flutter_test" in p.test_frameworks
        assert "lib/main.dart" in [e.lower() for e in p.recommended_entry_points]
        assert "lib/" in p.important_directories

    # ── Go service enriched ──
    def test_go_service_enriched(self) -> None:
        p = self._detect({
            "go.mod": "module example\n\ngo 1.21\n\nrequire github.com/gin-gonic/gin v1.9\n",
            "main.go": 'package main\nfunc main() {}\n',
            "internal/handlers/user_handler.go": "",
            "user_handler_test.go": "",
        }, "go.mod", "main.go", "internal/handlers/user_handler.go", "user_handler_test.go")
        assert p.profile_type == "go_service"
        assert "Go" in p.detected_languages
        assert "Gin" in p.detected_frameworks
        assert "REST" in p.api_styles
        assert "go test" in p.test_frameworks

    # ── Monorepo enriched ──
    def test_monorepo_enriched(self) -> None:
        p = self._detect({
            "pnpm-workspace.yaml": "packages:\n  - 'apps/*'\n  - 'packages/*'\n",
            "apps/web/package.json": '{"dependencies": {"next": "^14"}}',
            "apps/api/package.json": '{"dependencies": {"express": "^4"}}',
            "packages/ui/package.json": '{"dependencies": {"react": "^18"}}',
            "turbo.json": "",
        }, "pnpm-workspace.yaml", "turbo.json", "apps/web/package.json", "apps/api/package.json")
        assert p.profile_type == "monorepo"
        assert "pnpm" in p.package_managers or "npm" in p.package_managers
        assert len(p.detection_reasons) > 0

    # ── Docs only ──
    def test_docs_only(self) -> None:
        p = self._detect({
            "README.md": "# Project",
            "docs/guide.md": "## Guide",
            "docs/api.md": "## API",
        }, "README.md", "docs/guide.md", "docs/api.md")
        assert p.profile_type == "docs_only"
        assert p.confidence >= 0.8

    # ── Unknown ──
    def test_unknown(self) -> None:
        p = self._detect({"file.xyz": "", "data.bin": ""}, "file.xyz", "data.bin")
        assert p.profile_type == "unknown"

    # ── Node API ──
    def test_node_api_express(self) -> None:
        p = self._detect({
            "package.json": '{"dependencies": {"express": "^4"}}',
            "src/server.js": "",
        }, "src/server.js")
        assert p.profile_type == "node_api"
        assert "Express" in p.detected_frameworks

    # ── Model fields non-empty ──
    def test_important_fields_filled(self) -> None:
        p = self._detect({
            "requirements.txt": "fastapi\nuvicorn\npytest\nsqlalchemy\n",
            "main.py": "from fastapi import FastAPI\n",
            "README.md": "# Project",
            "Dockerfile": "FROM python:3.11",
        }, "main.py", "README.md", "Dockerfile")
        assert len(p.important_files) > 0
        assert len(p.detection_reasons) > 2
        assert len(p.package_managers) > 0
        assert len(p.api_styles) > 0
