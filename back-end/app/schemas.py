from typing import Any
from pydantic import BaseModel, Field, HttpUrl


class RepositoryProfile(BaseModel):
    profile_type: str = Field(description="Tipo de perfil detectado: python_library, python_api, python_cli, nextjs_app, react_app, angular_app, vue_app, dotnet_api, java_spring, flutter_app, go_service, php_laravel, ruby_rails, monorepo, docs_only, unknown")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Confianza en la detección del perfil (0-1).")
    detected_languages: list[str] = Field(default_factory=list, description="Lenguajes de programación detectados.")
    detected_frameworks: list[str] = Field(default_factory=list, description="Frameworks detectados.")
    package_managers: list[str] = Field(default_factory=list, description="Gestores de paquetes detectados.")
    build_tools: list[str] = Field(default_factory=list, description="Herramientas de build detectadas.")
    test_frameworks: list[str] = Field(default_factory=list, description="Frameworks de test detectados.")
    database_tools: list[str] = Field(default_factory=list, description="Herramientas de base de datos detectadas.")
    api_styles: list[str] = Field(default_factory=list, description="Estilos de API detectados (REST, GraphQL, etc.).")
    frontend_frameworks: list[str] = Field(default_factory=list, description="Frameworks frontend detectados.")
    backend_frameworks: list[str] = Field(default_factory=list, description="Frameworks backend detectados.")
    mobile_frameworks: list[str] = Field(default_factory=list, description="Frameworks mobile detectados.")
    important_files: list[str] = Field(default_factory=list, description="Archivos importantes recomendados para ingesta RAG.")
    important_directories: list[str] = Field(default_factory=list, description="Directorios importantes recomendados para revisión.")
    recommended_entry_points: list[str] = Field(default_factory=list, description="Puntos de entrada recomendados.")
    recommended_ingestion_paths: list[str] = Field(default_factory=list, description="Rutas recomendadas para ingesta RAG.")
    recommended_excluded_paths: list[str] = Field(default_factory=list, description="Rutas recomendadas para excluir de ingesta.")
    detection_reasons: list[str] = Field(default_factory=list, description="Razones que justificaron la detección del perfil.")
    warnings: list[str] = Field(default_factory=list, description="Advertencias sobre la detección.")


class ProjectSchema(BaseModel):
    project_name: str = Field(description="Nombre del proyecto o repositorio analizado.")
    project_purpose: str = Field(description="Propósito funcional del proyecto. Explica qué problema resuelve.")
    architecture_summary: str = Field(
        description=(
            "Resumen de la arquitectura general: frontend, backend, base de datos, "
            "servicios externos, workers, APIs y patrones importantes."
        )
    )
    core_technologies: list[str] = Field(
        description="Lenguajes, frameworks, librerías, bases de datos y herramientas principales detectadas."
    )
    entry_points: list[str] = Field(
        description="Archivos o rutas críticas de arranque como main.py, app.py, Program.cs, server.js, routers o controllers."
    )
    testing_status: str = Field(
        description="Estado de tests: frameworks detectados, ubicación de pruebas y brechas si no hay tests claros."
    )
    key_dependencies: list[str] = Field(description="Dependencias clave detectadas y su posible propósito.")
    important_directories: list[str] = Field(description="Directorios importantes que deberían revisarse o indexarse primero.")
    rag_ingestion_priority: list[str] = Field(
        description="Lista priorizada de archivos o carpetas recomendadas para chunking e ingesta RAG."
    )
    excluded_paths: list[str] = Field(description="Rutas o carpetas que deberían excluirse de la ingesta RAG.")
    risks_or_unknowns: list[str] = Field(
        description="Riesgos técnicos, información no determinada o áreas que requieren revisión manual."
    )


class AnalyzeRepositoryRequest(BaseModel):
    repo_url: HttpUrl = Field(description="URL pública HTTPS del repositorio GitHub a analizar.")


class AnalyzeFromPathRequest(BaseModel):
    name: str = Field(description="Nombre del repositorio para mostrar en el dashboard.")
    repo_path: str | None = Field(default=None, description="Ruta local al repositorio.")
    force_reindex: bool = Field(default=False, description="Si true, reanaliza aunque ya exista el analysis_id.")


class AnalyzeFromPathResponse(BaseModel):
    analysis_id: str
    name: str
    status: str
    repository_profile: dict[str, Any] = Field(default_factory=dict)
    chunks_count: int = 0


class DeleteResponse(BaseModel):
    success: bool
    analysis_id: str
    deleted: bool


class RepositoryListItem(BaseModel):
    analysis_id: str
    name: str
    profile_type: str
    status: str
    created_at: str
    updated_at: str
    repo_url: str = ""
    source_path: str = ""
    chunks_count: int = 0


class RepositoryListResponse(BaseModel):
    repositories: list[RepositoryListItem]


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    qdrant: str
    embedding_provider: str
    chat_model: str


class AnalyzeRepositoryResponse(BaseModel):
    analysis_id: str
    status: str
    repo_url: str
    project_schema: dict[str, Any]
    indexed_count: int
    output_dir: str


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, description="Pregunta o término de búsqueda semántica sobre el repositorio.")
    analysis_id: str | None = Field(default=None, description="ID de análisis para filtrar resultados de un repo específico.")
    limit: int = Field(default=5, ge=1, le=20, description="Cantidad máxima de resultados.")


class SearchResult(BaseModel):
    score: float
    reranked_score: float | None = Field(default=None, description="Score after file-aware re-ranking (if applicable).")
    match_reason: str = Field(default="semantic_match", description="Razón del match: explicit_file_path_match, filename_match, semantic_match")
    path: str
    chunk_id: str
    chunk_index: int = Field(default=0, description="Índice del chunk dentro del archivo.")
    source_type: str = Field(default="unknown", description="Tipo de fuente: code, test, doc, config, schema, report, unknown")
    language: str | None = Field(default=None, description="Lenguaje de programación del chunk (python, markdown, yaml, json).")
    symbol_name: str | None = Field(default=None, description="Nombre del símbolo (función, clase, sección).")
    symbol_type: str | None = Field(default=None, description="Tipo de símbolo: function, class, test_function, fastapi_endpoint, markdown_section, yaml_section, json_section, generic.")
    start_line: int | None = Field(default=None, description="Línea de inicio del chunk en el archivo original.")
    end_line: int | None = Field(default=None, description="Línea final del chunk en el archivo original.")
    content: str
    content_preview: str = Field(default="", description="Vista previa del contenido (primeros 300 caracteres).")
    metadata: dict[str, Any]


class SearchResponse(BaseModel):
    query: str
    results_count: int
    results: list[SearchResult]


class AskRequest(BaseModel):
    question: str = Field(min_length=1, description="Pregunta para responder usando el código indexado.")
    analysis_id: str | None = Field(default=None, description="ID de análisis para filtrar el repo consultado.")
    limit: int = Field(default=6, ge=1, le=20, description="Cantidad de chunks recuperados como contexto.")


class AskSource(BaseModel):
    file_path: str = Field(description="Ruta del archivo donde se encontró el chunk.")
    chunk_id: str = Field(description="Identificador único del chunk.")
    score: float = Field(description="Puntaje de similitud semántica original (0-1).")
    reranked_score: float | None = Field(default=None, description="Score after file-aware re-ranking (if applicable).")
    source_type: str = Field(default="unknown", description="Tipo de fuente: code, test, doc, config, schema, report, unknown")
    language: str | None = Field(default=None, description="Lenguaje de programación del chunk.")
    chunk_index: int = Field(default=0, description="Índice del chunk dentro del archivo.")
    symbol_name: str | None = Field(default=None, description="Nombre del símbolo (función, clase, sección).")
    symbol_type: str | None = Field(default=None, description="Tipo de símbolo: function, class, test_function, fastapi_endpoint, markdown_section, etc.")
    start_line: int | None = Field(default=None, description="Línea de inicio del chunk en el archivo original.")
    end_line: int | None = Field(default=None, description="Línea final del chunk en el archivo original.")
    match_reason: str = Field(default="semantic_match", description="Razón del match: explicit_file_path_match, filename_match, semantic_match")
    content_preview: str = Field(description="Vista previa del contenido del chunk (primeros 300 caracteres).")


class AskWarning(BaseModel):
    type: str = Field(description="Tipo de warning: missing_requested_file, missing_requested_symbol, missing_line_metadata, schema_only_answer")
    message: str = Field(description="Mensaje descriptivo del warning.")
    value: str | None = Field(default=None, description="Valor asociado al warning (archivo, símbolo, etc.).")


class AskResponse(BaseModel):
    question: str
    analysis_id: str | None = Field(default=None, description="ID de análisis si se proporcionó.")
    answer: str
    sources: list[AskSource]
    warnings: list[AskWarning] = Field(default_factory=list, description="Advertencias sobre la calidad del contexto recuperado.")


class ChunkInfo(BaseModel):
    chunk_id: str = Field(description="Identificador único del chunk.")
    file_path: str = Field(description="Ruta del archivo indexado.")
    chunk_index: int = Field(description="Índice del chunk dentro del archivo.")
    source_type: str = Field(default="unknown", description="Tipo de fuente: code, test, doc, config, schema, report, unknown")
    language: str | None = Field(default=None, description="Lenguaje de programación del chunk.")
    symbol_name: str | None = Field(default=None, description="Nombre del símbolo (función, clase, sección).")
    symbol_type: str | None = Field(default=None, description="Tipo de símbolo: function, class, test_function, fastapi_endpoint, etc.")
    start_line: int | None = Field(default=None, description="Línea de inicio del chunk en el archivo original.")
    end_line: int | None = Field(default=None, description="Línea final del chunk en el archivo original.")
    content_preview: str = Field(description="Vista previa del contenido (primeros 200 caracteres).")
    content_length: int = Field(description="Longitud total del contenido del chunk.")


class ChunksListResponse(BaseModel):
    analysis_id: str = Field(description="ID del análisis.")
    count: int = Field(description="Cantidad total de chunks indexados.")
    chunks: list[ChunkInfo]


class FileInfo(BaseModel):
    file_path: str = Field(description="Ruta del archivo indexado.")
    chunks_count: int = Field(description="Cantidad de chunks generados para este archivo.")
    languages: list[str] = Field(default_factory=list, description="Lenguajes detectados en el archivo.")
    symbols_count: int = Field(default=0, description="Cantidad de símbolos distintos chunked en este archivo.")


class FilesListResponse(BaseModel):
    analysis_id: str = Field(description="ID del análisis.")
    count: int = Field(description="Cantidad de archivos únicos indexados.")
    files: list[FileInfo]
