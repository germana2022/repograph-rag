def detect_stack(extracted_files: dict[str, str]) -> tuple[list[str], str]:
    files = set(extracted_files.keys())
    stack: list[str] = []
    project_type = "No determinado"

    joined_names = "\n".join(files).lower()

    if "package.json" in files:
        content = extracted_files.get("package.json", "").lower()
        stack.append("Node.js / JavaScript / TypeScript")
        if "react" in content:
            stack.append("React")
            project_type = "Frontend or Fullstack web application"
        if "next" in content:
            stack.append("Next.js")
            project_type = "Next.js fullstack application"
        if "express" in content or "fastify" in content or "nestjs" in content:
            stack.append("Node.js backend API")
            project_type = "Backend API or fullstack application"

    if "requirements.txt" in files or "pyproject.toml" in files or any(name.endswith(".py") for name in files):
        stack.append("Python")
        content = "\n".join(extracted_files.values()).lower()
        if "fastapi" in content:
            stack.append("FastAPI")
            project_type = "Python API"
        elif "django" in content:
            stack.append("Django")
            project_type = "Django web application"
        elif "flask" in content:
            stack.append("Flask")
            project_type = "Flask API/web application"

    if any(name.endswith(".csproj") for name in files) or ".sln" in joined_names:
        stack.append(".NET / C#")
        project_type = ".NET application or API"

    if "pom.xml" in files:
        stack.append("Java / Maven")
        project_type = "Java application"

    if "docker-compose.yml" in files or "docker-compose.yaml" in files or "Dockerfile" in files:
        stack.append("Docker")

    return sorted(set(stack)), project_type
