"""Deterministic repository profile detection with enriched metadata."""

import json
import re
from pathlib import Path
from typing import Any

from app.schemas import RepositoryProfile


# ── Helpers ──


def _has_file(files: set[str], *names: str) -> bool:
    """Check if any file path ENDS with one of the given names.

    Supports both exact matches (``package.json``) and paths (``apps/web/package.json``).
    """
    for f in files:
        low_f = f.lower()
        for n in names:
            n_low = n.lower()
            if low_f == n_low or low_f.endswith("/" + n_low) or low_f.endswith("\\" + n_low):
                return True
    return False


def _has_dir_in_tree(tree: str, *dirs: str) -> bool:
    low = tree.lower()
    return any(f"/{d}/" in low or f"├── {d}/" in low for d in dirs)


def _count_ext(files: set[str], ext: str) -> int:
    return sum(1 for f in files if f.lower().endswith(ext))


def _content_has(content: str | None, *keywords: str) -> bool:
    if not content:
        return False
    low = content.lower()
    return any(k.lower() in low for k in keywords)


def _any_file_by_ext(files: set[str], *exts: str) -> bool:
    return any(f.lower().endswith(e) for e in exts for f in files)


def _has_dir_anywhere(tree: str, *dirs: str) -> bool:
    """Check if any of the dir patterns appear in the tree."""
    low = tree.lower()
    for d in dirs:
        d_norm = d.strip("/").lower()
        if f"/{d_norm}/" in low or f"├── {d_norm}/" in low or f"└── {d_norm}/" in low:
            return True
        if f"/{d_norm}/" in low.replace("├── ", "/").replace("└── ", "/"):
            return True
    return False


def _detect_pm(files: set[str]) -> str:
    if _has_file(files, "pnpm-lock.yaml", "pnpm-workspace.yaml"):
        return "pnpm"
    if _has_file(files, "yarn.lock"):
        return "yarn"
    if _has_file(files, "package-lock.json"):
        return "npm"
    return "npm"


# ── Enrichment phase (runs for ANY profile type) ──


def _enrich(files: set[str], contents: dict[str, str], tree: str) -> dict[str, Any]:
    """Scan ALL evidence and return enriched metadata independent of profile type."""
    reasons: list[str] = []
    warnings: list[str] = []
    langs: set[str] = set()
    frameworks: set[str] = set()
    pkg_managers: set[str] = set()
    build_tools: set[str] = set()
    test_fw: set[str] = set()
    db_tools: set[str] = set()
    api_styles: set[str] = set()
    frontend: set[str] = set()
    backend: set[str] = set()
    mobile: set[str] = set()
    important_files: set[str] = set()
    important_dirs: set[str] = set()
    entry_points: set[str] = set()
    ingestion_paths: set[str] = set()
    excluded: list[str] = [".git", "node_modules", "dist", "build", ".venv", "venv", "__pycache__",
                           ".pytest_cache", ".mypy_cache", ".ruff_cache", ".next", ".nuxt", "out",
                           "coverage", "bin", "obj", "target", ".dart_tool", "android/build",
                           "ios/Pods", ".gradle", ".idea", ".vscode", ".env", ".env.local"]

    pkg_json_raw: str | None = contents.get("package.json")
    pkg_json_data: dict | None = None
    if pkg_json_raw:
        try:
            pkg_json_data = json.loads(pkg_json_raw)
        except json.JSONDecodeError:
            pass
    pkg_deps_str = json.dumps(pkg_json_data) if pkg_json_data else ""

    # ── 1. Languages ──
    extensions = {
        ".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript",
        ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
        ".cs": "C#", ".java": "Java", ".dart": "Dart", ".go": "Go",
        ".php": "PHP", ".rb": "Ruby", ".rs": "Rust", ".kt": "Kotlin", ".swift": "Swift",
    }
    for ext, lang in extensions.items():
        if _count_ext(files, ext) > 0:
            langs.add(lang)

    # ── 2. Package managers ──
    if _has_file(files, "package.json", "package-lock.json"):
        pkg_managers.add(_detect_pm(files))
    if _has_file(files, "pyproject.toml"):
        pkg_managers.add("poetry" if _content_has(contents.get("pyproject.toml"), "[tool.poetry]") else "pip")
    if _has_file(files, "requirements.txt"):
        pkg_managers.add("pip")
    if _has_file(files, "Pipfile"):
        pkg_managers.add("pipenv")
    if _has_file(files, "uv.lock"):
        pkg_managers.add("uv")
    if _has_file(files, "go.mod"):
        pkg_managers.add("go modules")
    if _has_file(files, "Cargo.toml"):
        pkg_managers.add("cargo")
    if _has_file(files, "pubspec.yaml"):
        pkg_managers.add("pub")
    if _has_file(files, "Gemfile"):
        pkg_managers.add("bundler")
    if _has_file(files, "composer.json"):
        pkg_managers.add("composer")
    if _has_file(files, "pom.xml"):
        pkg_managers.add("maven")
    if _has_file(files, "build.gradle", "settings.gradle"):
        pkg_managers.add("gradle")
    if _any_file_by_ext(files, ".csproj") or _any_file_by_ext(files, ".sln"):
        pkg_managers.add("nuget")

    # ── 3. Build tools ──
    if _has_file(files, "Makefile"):
        build_tools.add("make")
        reasons.append("Found Makefile")
    if _has_file(files, "Dockerfile"):
        build_tools.add("docker")
        reasons.append("Found Dockerfile")
    if _has_file(files, "docker-compose.yml", "docker-compose.yaml", "compose.yml"):
        build_tools.add("docker compose")
    if _has_file(files, ".github/workflows") or _has_dir_in_tree(tree, ".github"):
        build_tools.add("GitHub Actions")
        reasons.append("Found .github directory")
    if _has_file(files, "vite.config.ts", "vite.config.js"):
        build_tools.add("Vite")
        reasons.append("Found Vite config")
    if _has_file(files, "webpack.config.js", "webpack.config.ts"):
        build_tools.add("Webpack")
    if _has_file(files, "rollup.config.js"):
        build_tools.add("Rollup")
    if _has_file(files, "turbo.json"):
        build_tools.add("Turborepo")
        reasons.append("Found turbo.json")
    if _has_file(files, "nx.json"):
        build_tools.add("Nx")

    # ── 4. Test frameworks ──
    # Python
    if _has_file(files, "pytest.ini", "pyproject.toml") and _content_has(contents.get("pyproject.toml"), "pytest"):
        test_fw.add("pytest")
        reasons.append("Found pytest configuration")
    if _content_has(contents.get("requirements.txt"), "pytest"):
        test_fw.add("pytest")
        reasons.append("Found pytest dependency")
    if _has_dir_in_tree(tree, "tests", "test") and "Python" in langs:
        if not test_fw:
            test_fw.add("unittest")
            reasons.append("Found tests/ directory in Python project")

    # JS/TS
    if _content_has(pkg_deps_str, '"vitest"'):
        test_fw.add("Vitest")
        reasons.append("Found vitest dependency")
    if _has_file(files, "vitest.config.ts", "vitest.config.js"):
        test_fw.add("Vitest")
        reasons.append("Found Vitest config")
    if _content_has(pkg_deps_str, '"jest"'):
        test_fw.add("Jest")
        reasons.append("Found jest dependency")
    if _has_file(files, "jest.config.ts", "jest.config.js"):
        test_fw.add("Jest")
        reasons.append("Found Jest config")
    if _content_has(pkg_deps_str, '"@playwright/test"'):
        test_fw.add("Playwright")
        reasons.append("Found Playwright dependency")
    if _has_file(files, "playwright.config.ts", "playwright.config.js"):
        test_fw.add("Playwright")
        reasons.append("Found Playwright config")
    if _content_has(pkg_deps_str, '"cypress"'):
        test_fw.add("Cypress")
        reasons.append("Found Cypress dependency")
    if _content_has(pkg_deps_str, '"@testing-library/react"'):
        test_fw.add("React Testing Library")
        reasons.append("Found React Testing Library dependency")

    # .NET
    if _content_has(pkg_deps_str, '"xunit"') or _any_file_by_ext(files, ".cs"):
        for f, c in contents.items():
            if f.endswith(".csproj") and _content_has(c, "xunit"):
                test_fw.add("xUnit")
                reasons.append("Found xUnit in .csproj")
                break

    # Java
    if _content_has(contents.get("pom.xml"), "junit") or _content_has(contents.get("build.gradle"), "junit"):
        test_fw.add("JUnit")
        reasons.append("Found JUnit dependency")

    # Flutter
    if _content_has(contents.get("pubspec.yaml"), "flutter_test"):
        test_fw.add("flutter_test")
        reasons.append("Found flutter_test dependency")

    # Go
    go_test_files = [f for f in files if f.endswith("_test.go")]
    if go_test_files:
        test_fw.add("go test")
        reasons.append(f"Found {len(go_test_files)} Go test file(s)")

    # PHP
    if _has_file(files, "phpunit.xml", "phpunit.xml.dist"):
        test_fw.add("PHPUnit")
        reasons.append("Found PHPUnit config")
    if _content_has(contents.get("composer.json"), "phpunit"):
        test_fw.add("PHPUnit")

    # Ruby
    if _has_file(files, ".rspec") or _has_dir_in_tree(tree, "spec"):
        test_fw.add("RSpec")
        reasons.append("Found RSpec configuration")

    # ── 5. Database tools ──
    if _has_file(files, "prisma/schema.prisma") or _any_file_by_ext(files, ".prisma"):
        db_tools.add("Prisma")
        reasons.append("Found Prisma schema")
        prisma_content = contents.get("prisma/schema.prisma", "") or contents.get("schema.prisma", "")
        if _content_has(prisma_content, "sqlite"):
            db_tools.add("SQLite")
            reasons.append("Found SQLite provider in Prisma schema")
        elif _content_has(prisma_content, "postgresql"):
            db_tools.add("PostgreSQL")
            reasons.append("Found PostgreSQL provider in Prisma schema")
        elif _content_has(prisma_content, "mysql"):
            db_tools.add("MySQL")
            reasons.append("Found MySQL provider in Prisma schema")
        elif _content_has(prisma_content, "mongodb"):
            db_tools.add("MongoDB")
            reasons.append("Found MongoDB provider in Prisma schema")

    if _content_has(pkg_deps_str, '"@prisma/client"'):
        db_tools.add("Prisma")
    if _content_has(pkg_deps_str, '"mongoose"'):
        db_tools.add("MongoDB")
        reasons.append("Found mongoose dependency")
    if _content_has(pkg_deps_str, '"typeorm"'):
        db_tools.add("TypeORM")
        reasons.append("Found TypeORM dependency")
    if _content_has(pkg_deps_str, '"sequelize"'):
        db_tools.add("Sequelize")
        reasons.append("Found Sequelize dependency")
    if _content_has(pkg_deps_str, '"drizzle-orm"'):
        db_tools.add("Drizzle")
        reasons.append("Found Drizzle ORM dependency")
    if _content_has(pkg_deps_str, '"firebase"', '"firebase-admin"'):
        db_tools.add("Firebase")
        reasons.append("Found Firebase dependency")
    if _content_has(pkg_deps_str, '"redis"'):
        db_tools.add("Redis")
        reasons.append("Found Redis dependency")

    if _content_has(contents.get("requirements.txt"), "sqlalchemy"):
        db_tools.add("SQLAlchemy")
        reasons.append("Found SQLAlchemy dependency")
    if _content_has(contents.get("requirements.txt"), "alembic"):
        db_tools.add("Alembic")
        reasons.append("Found Alembic dependency")
    if _content_has(contents.get("requirements.txt"), "django"):
        db_tools.add("Django ORM")
    if _content_has(contents.get("requirements.txt"), "psycopg2", "asyncpg"):
        db_tools.add("PostgreSQL")
        reasons.append("Found PostgreSQL adapter")
    if _content_has(contents.get("requirements.txt"), "pymongo", "motor"):
        db_tools.add("MongoDB")

    if _content_has(contents.get("pom.xml"), "spring-boot-starter-data-jpa"):
        db_tools.add("Hibernate / JPA")
        reasons.append("Found spring-boot-starter-data-jpa")
    if _content_has(contents.get("pom.xml"), "h2"):
        db_tools.add("H2")
    if _content_has(contents.get("pom.xml"), "postgresql"):
        db_tools.add("PostgreSQL")

    if _content_has(contents.get("appsettings.json"), "EntityFramework"):
        db_tools.add("Entity Framework Core")
        reasons.append("Found Entity Framework in appsettings")

    def _has_dir_in_files(dir_name: str) -> bool:
        """Check if any file path is inside a given directory."""
        d = dir_name.strip("/").lower().replace("\\", "/")
        for f in files:
            norm = f.replace("\\", "/").lower()
            if norm.startswith(d + "/") or f"/{d}/" in norm:
                return True
        return False

    def _has_dir_either(dir_name: str) -> bool:
        return _has_dir_in_tree(tree, dir_name) or _has_dir_in_files(dir_name)

    # ── 6. API styles ──
    if _has_dir_either("src/app/api") or _has_dir_either("app/api"):
        api_styles.add("Next.js Route Handlers")
        api_styles.add("REST")
        reasons.append("Found Next.js API routes directory")
    if _has_file(files, "openapi.yaml", "openapi.yml", "openapi.json", "swagger.yaml"):
        api_styles.add("OpenAPI")
        reasons.append("Found OpenAPI specification")
    if _has_dir_either("graphql") or _content_has(pkg_deps_str, '"graphql"', '"apollo"'):
        api_styles.add("GraphQL")
        reasons.append("Found GraphQL")
    if _any_file_by_ext(files, ".proto"):
        api_styles.add("gRPC")
        reasons.append("Found .proto files")
    if _has_dir_either("Controllers"):
        api_styles.add("REST")
        if _any_file_by_ext(files, ".cs"):
            api_styles.add("ASP.NET Controllers")
        elif "Java" in langs:
            api_styles.add("Spring Controllers")
        reasons.append("Found Controllers directory")
    if _has_dir_either("routes") or _has_dir_either("routers"):
        api_styles.add("REST")
        if "Python" in langs:
            api_styles.add("FastAPI Routes" if _content_has(contents.get("requirements.txt"), "fastapi") else "REST")
        reasons.append("Found routes/routers directory")

    # ── 7. Frontend frameworks ──
    if _content_has(pkg_deps_str, '"next"'):
        frontend.add("Next.js")
        frontend.add("React")
        frameworks.add("Next.js")
        frameworks.add("React")
        reasons.append("Found next dependency")
    if _content_has(pkg_deps_str, '"react"') and "Next.js" not in frontend:
        frontend.add("React")
        frameworks.add("React")
        reasons.append("Found react dependency")
    if _content_has(pkg_deps_str, '"@angular/core"') or _has_file(files, "angular.json"):
        frontend.add("Angular")
        frameworks.add("Angular")
        reasons.append("Found Angular")
    if _content_has(pkg_deps_str, '"vue"') or _count_ext(files, ".vue") > 0:
        frontend.add("Vue")
        frameworks.add("Vue")
        reasons.append("Found Vue")
    if _content_has(pkg_deps_str, '"tailwindcss"') or _has_file(files, "tailwind.config.ts", "tailwind.config.js"):
        frontend.add("Tailwind")
        reasons.append("Found Tailwind CSS")

    # ── 8. Backend frameworks ──
    if _content_has(pkg_deps_str, '"express"'):
        backend.add("Express")
        frameworks.add("Express")
        reasons.append("Found express dependency")
    if _content_has(pkg_deps_str, '"fastify"'):
        backend.add("Fastify")
        frameworks.add("Fastify")
        reasons.append("Found fastify dependency")
    if _content_has(pkg_deps_str, '"@nestjs/core"'):
        backend.add("NestJS")
        frameworks.add("NestJS")
        reasons.append("Found NestJS dependency")
    if _content_has(pkg_deps_str, '"koa"'):
        backend.add("Koa")
        frameworks.add("Koa")

    if _content_has(contents.get("requirements.txt"), "fastapi") or _content_has(contents.get("pyproject.toml"), "fastapi"):
        backend.add("FastAPI")
        frameworks.add("FastAPI")
        if "REST" not in api_styles:
            api_styles.add("REST")
        reasons.append("Found FastAPI dependency")
    if _content_has(contents.get("requirements.txt"), "flask"):
        backend.add("Flask")
        frameworks.add("Flask")
        reasons.append("Found Flask dependency")
    if _content_has(contents.get("requirements.txt"), "django"):
        backend.add("Django")
        frameworks.add("Django")
        reasons.append("Found Django dependency")

    if _any_file_by_ext(files, ".csproj") and (_has_file(files, "Program.cs") or _has_dir_either("Controllers")):
        backend.add("ASP.NET Core")
        frameworks.add("ASP.NET Core")
        api_styles.add("REST")
        reasons.append("Found .NET project with controllers")

    if (_has_file(files, "pom.xml") and _content_has(contents.get("pom.xml"), "spring-boot")) or \
       (_has_file(files, "build.gradle") and _content_has(contents.get("build.gradle"), "spring-boot")):
        backend.add("Spring Boot")
        frameworks.add("Spring Boot")
        api_styles.add("REST")
        api_styles.add("Spring Controllers")
        reasons.append("Found Spring Boot")

    if _content_has(contents.get("pubspec.yaml"), "flutter"):
        mobile.add("Flutter")
        frameworks.add("Flutter")
        reasons.append("Found Flutter")

    if _has_file(files, "go.mod"):
        if _content_has(contents.get("go.mod"), "gin-gonic"):
            backend.add("Gin")
            frameworks.add("Gin")
            reasons.append("Found Gin framework")
        elif _content_has(contents.get("go.mod"), "labstack/echo"):
            backend.add("Echo")
            frameworks.add("Echo")
        elif _content_has(contents.get("go.mod"), "gofiber"):
            backend.add("Fiber")
            frameworks.add("Fiber")
        else:
            backend.add("Go net/http")
            frameworks.add("Go Standard Library")
        api_styles.add("REST")

    if _content_has(contents.get("composer.json"), "laravel"):
        backend.add("Laravel")
        frameworks.add("Laravel")
        reasons.append("Found Laravel")
    if _content_has(contents.get("Gemfile"), "rails"):
        backend.add("Ruby on Rails")
        frameworks.add("Ruby on Rails")
        reasons.append("Found Ruby on Rails")

    # ── 9. Important files ──
    generic_important = [
        "README.md", "readme.md", "Readme.md", "LICENSE", "CONTRIBUTING.md",
        "CHANGELOG.md", "CODE_OF_CONDUCT.md", "SECURITY.md",
    ]
    for name in generic_important:
        if _has_file(files, name):
            important_files.add(name)

    config_files = [
        "package.json", "requirements.txt", "pyproject.toml", "Dockerfile",
        "docker-compose.yml", "openapi.yaml", "openapi.yml",
        "tsconfig.json", "vite.config.ts", "next.config.ts", "angular.json",
        "pom.xml", "build.gradle", ".sln", "appsettings.json",
        "pubspec.yaml", "go.mod", "composer.json", "Gemfile",
        "Makefile", ".env.example",
    ]
    for name in config_files:
        if _has_file(files, name):
            important_files.add(name)

    stack_specific = {
        "prisma/schema.prisma", "schema.prisma",
        "Program.cs", "Startup.cs",
        "lib/main.dart", "main.go", "main.py", "app.py",
        "manage.py", "artisan",
    }
    for name in stack_specific:
        if _has_file(files, name):
            important_files.add(name)

    # ── 10. Important directories ──
    dir_patterns = [
        "src", "app", "src/app", "src/app/api", "src/components", "src/services",
        "src/schemas", "src/lib", "src/hooks", "src/utils", "src/helpers",
        "tests", "test", "__tests__", "spec",
        "prisma", "docs", "api",
        "Controllers", "Services", "Models", "Repositories", "Hubs", "Middleware",
        "src/main/java", "src/test",
        "lib", "lib/screens", "lib/widgets", "lib/providers", "lib/models",
        "cmd", "internal", "pkg",
        "routes", "routers", "controllers",
        "app/controllers", "app/models", "app/views",
        "components", "pages",
        "public", "assets", "styles", "config",
    ]

    def _file_proves_dir(file_path: str, dir_name: str) -> bool:
        """Check if a file path is inside a directory (proves dir exists)."""
        norm = file_path.replace("\\", "/").lower()
        dir_norm = dir_name.strip("/").lower()
        return norm.startswith(dir_norm + "/") or f"/{dir_norm}/" in norm

    for d in dir_patterns:
        d_norm = d.strip("/").lower()
        if _has_dir_anywhere(tree, d) or any(_file_proves_dir(f, d_norm) for f in files):
            important_dirs.add(f"{d}/")

    # ── 11. Entry points ──
    py_entries = ["main.py", "app.py", "manage.py", "cli.py"]
    for e in py_entries:
        if _has_file(files, e):
            entry_points.add(e)
        for p in ["src/", "app/"]:
            if _has_file(files, f"{p}{e}"):
                entry_points.add(f"{p}{e}")
    if _has_file(files, "Program.cs"):
        entry_points.add("Program.cs")
    if _has_file(files, "lib/main.dart"):
        entry_points.add("lib/main.dart")
    if _has_file(files, "main.go"):
        entry_points.add("main.go")
    if _has_dir_in_tree(tree, "cmd"):
        entry_points.add("cmd/")
    if _has_file(files, "next.config.ts", "next.config.js"):
        entry_points.add("src/app/page.tsx") if _has_dir_in_tree(tree, "app") else None
    if "Ruby on Rails" in backend:
        entry_points.add("config/routes.rb")

    # ── 12. Ingestion paths ──
    if "Python" in langs:
        ingestion_paths.update(["src/", "tests/", "README.md"])
    if "TypeScript" in langs or "JavaScript" in langs:
        ingestion_paths.update(["src/", "tests/", "README.md", "prisma/", "package.json"])
    if "C#" in langs:
        ingestion_paths.update(["Controllers/", "Services/", "Models/", "Tests/", "README.md", "Program.cs"])
    if "Java" in langs:
        ingestion_paths.update(["src/main/java/", "src/test/", "README.md", "pom.xml"])
    if "Dart" in langs:
        ingestion_paths.update(["lib/", "test/", "README.md", "pubspec.yaml"])
    if "Go" in langs:
        ingestion_paths.update(["cmd/", "internal/", "README.md", "go.mod"])

    # ── 13. Detection reasons from enriched fields ──
    # (reasons are added inline above as each item is detected)

    return {
        "reasons": reasons,
        "warnings": warnings,
        "langs": langs,
        "frameworks": frameworks,
        "pkg_managers": pkg_managers,
        "build_tools": build_tools,
        "test_fw": test_fw,
        "db_tools": db_tools,
        "api_styles": api_styles,
        "frontend": frontend,
        "backend": backend,
        "mobile": mobile,
        "important_files": sorted(important_files),
        "important_dirs": sorted(important_dirs),
        "entry_points": sorted(entry_points),
        "ingestion_paths": sorted(ingestion_paths),
        "excluded": excluded,
    }


# ── Profile type detection ──


def _detect_profile_type(files: set[str], contents: dict[str, str], tree: str, enrich: dict) -> tuple[str, float, list[str]]:
    """Determine profile_type and confidence based on strong signals."""
    reasons: list[str] = []
    langs = enrich["langs"]
    frameworks = enrich["frameworks"]
    backend = enrich["backend"]

    code_files = sum(
        _count_ext(files, e) for e in [".py", ".ts", ".tsx", ".js", ".jsx", ".cs", ".java", ".dart", ".go", ".php", ".rb", ".rs", ".kt", ".swift"]
    )
    doc_files = _count_ext(files, ".md") + _count_ext(files, ".rst") + _count_ext(files, ".txt")

    has_pkg_json = _has_file(files, "package.json")
    pkg_json_raw = contents.get("package.json")
    pkg_json_data = None
    if pkg_json_raw:
        try:
            pkg_json_data = json.loads(pkg_json_raw)
        except json.JSONDecodeError:
            pass
    pkg_deps_str = json.dumps(pkg_json_data) if pkg_json_data else ""

    # ── Monorepo ──
    multi_pkg_json = sum(1 for f in files if f.endswith("package.json")) > 1
    has_workspace = _has_file(files, "pnpm-workspace.yaml", "turbo.json", "nx.json", "lerna.json")
    has_multi_apps = _has_dir_anywhere(tree, "packages", "apps")
    if multi_pkg_json or has_workspace or has_multi_apps:
        reasons.append("Multiple application roots detected; classified as monorepo")
        return "monorepo", 0.85, reasons

    # ── Docs only ──
    if code_files == 0 and doc_files > 0:
        reasons.append("Only documentation files found (.md, .rst, .txt)")
        return "docs_only", 0.9, reasons
    if code_files == 0 and _has_file(files, "Dockerfile", "docker-compose.yml"):
        return "docs_only", 0.6, reasons

    # ── Flutter ──
    if _content_has(contents.get("pubspec.yaml"), "flutter"):
        reasons.append("Found pubspec.yaml with flutter dependency")
        return "flutter_app", 0.9, reasons

    # ── Next.js ──
    if _content_has(pkg_deps_str, '"next"'):
        has_next_config = _has_file(files, "next.config.ts", "next.config.js", "next.config.mjs")
        has_app_dir = _has_dir_anywhere(tree, "app")
        if has_next_config or has_app_dir:
            reasons.append("Found package.json with next dependency and next.config or app directory")
            return "nextjs_app", 0.92, reasons

    # ── React ──
    if has_pkg_json and _content_has(pkg_deps_str, '"react"') and not _content_has(pkg_deps_str, '"next"'):
        reasons.append("Found package.json with react dependency (no next)")
        return "react_app", 0.85, reasons

    # ── Angular ──
    if _has_file(files, "angular.json") or _content_has(pkg_deps_str, '"@angular/core"'):
        reasons.append("Found angular.json or @angular/core dependency")
        return "angular_app", 0.85, reasons

    # ── Vue ──
    if _content_has(pkg_deps_str, '"vue"') or _count_ext(files, ".vue") > 0:
        reasons.append("Found Vue files")
        return "vue_app", 0.85, reasons

    # ── Node API ──
    if has_pkg_json and _content_has(pkg_deps_str, "express", "fastify", "nestjs", "koa"):
        reasons.append("Found package.json with Node.js API framework")
        return "node_api", 0.85, reasons

    # ── .NET ──
    if (_any_file_by_ext(files, ".sln") or _any_file_by_ext(files, ".csproj")):
        reasons.append("Found .NET solution or project file")
        return "dotnet_api", 0.88, reasons

    # ── Java Spring ──
    has_pom = _has_file(files, "pom.xml")
    has_gradle = _has_file(files, "build.gradle")
    if has_pom and _content_has(contents.get("pom.xml"), "spring-boot"):
        reasons.append("Found pom.xml with spring-boot")
        return "java_spring", 0.88, reasons
    if has_gradle and _content_has(contents.get("build.gradle"), "spring-boot"):
        reasons.append("Found build.gradle with spring-boot")
        return "java_spring", 0.88, reasons

    # ── Go ──
    if _has_file(files, "go.mod"):
        reasons.append("Found go.mod")
        return "go_service", 0.85, reasons

    # ── PHP / Laravel ──
    if _has_file(files, "composer.json") and (_has_file(files, "artisan") or _content_has(contents.get("composer.json"), "laravel")):
        reasons.append("Found composer.json with Laravel or artisan")
        return "php_laravel", 0.85, reasons

    # ── Ruby / Rails ──
    if _has_file(files, "Gemfile") and _content_has(contents.get("Gemfile"), "rails"):
        reasons.append("Found Gemfile with rails")
        return "ruby_rails", 0.85, reasons

    # ── Python ──
    if "Python" in langs:
        has_fastapi = _content_has(contents.get("requirements.txt"), "fastapi") or _content_has(contents.get("pyproject.toml"), "fastapi")
        has_flask = _content_has(contents.get("requirements.txt"), "flask") or _content_has(contents.get("pyproject.toml"), "flask")
        has_django = _content_has(contents.get("requirements.txt"), "django") or _content_has(contents.get("pyproject.toml"), "django")
        has_cli = _content_has(contents.get("main.py"), "argparse") or _has_file(files, "cli.py")
        if has_fastapi:
            reasons.append("Found FastAPI dependency")
            return "python_api", 0.9, reasons
        if has_flask:
            reasons.append("Found Flask dependency")
            return "python_api", 0.85, reasons
        if has_django:
            reasons.append("Found Django dependency")
            return "python_api", 0.85, reasons
        if has_cli:
            reasons.append("Python project with CLI indicators")
            return "python_cli", 0.8, reasons
        reasons.append("Python project with no evident web framework")
        return "python_library", 0.75, reasons

    # ── Fallback ──
    reasons.append("No strong profile indicators detected")
    if langs:
        reasons.append(f"Languages detected: {', '.join(sorted(langs))}")
    return "unknown", 0.3, reasons


def _build_profile(
    profile_type: str, confidence: float, profile_reasons: list[str],
    enrich: dict[str, Any],
) -> RepositoryProfile:
    all_reasons = profile_reasons + enrich["reasons"]
    return RepositoryProfile(
        profile_type=profile_type,
        confidence=confidence,
        detected_languages=sorted(enrich["langs"]),
        detected_frameworks=sorted(enrich["frameworks"]),
        package_managers=sorted(enrich["pkg_managers"]),
        build_tools=sorted(enrich["build_tools"]),
        test_frameworks=sorted(enrich["test_fw"]),
        database_tools=sorted(enrich["db_tools"]),
        api_styles=sorted(enrich["api_styles"]),
        frontend_frameworks=sorted(enrich["frontend"]),
        backend_frameworks=sorted(enrich["backend"]),
        mobile_frameworks=sorted(enrich["mobile"]),
        important_files=enrich["important_files"],
        important_directories=enrich["important_dirs"],
        recommended_entry_points=enrich["entry_points"],
        recommended_ingestion_paths=enrich["ingestion_paths"],
        recommended_excluded_paths=enrich["excluded"],
        detection_reasons=all_reasons,
        warnings=enrich["warnings"],
    )


class RepositoryProfileService:
    """Service that detects the repository profile from extracted information."""

    def detect(
        self,
        extracted_files: dict[str, str],
        directory_tree: str,
    ) -> RepositoryProfile:
        files_set = set(extracted_files.keys())

        # Phase 1: enrich all fields from ALL evidence
        enrich = _enrich(files_set, extracted_files, directory_tree)

        # Phase 2: determine profile type
        profile_type, confidence, profile_reasons = _detect_profile_type(
            files_set, extracted_files, directory_tree, enrich
        )

        # Phase 3: build final profile
        return _build_profile(profile_type, confidence, profile_reasons, enrich)
