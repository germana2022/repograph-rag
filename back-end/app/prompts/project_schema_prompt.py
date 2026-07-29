PROJECT_SCHEMA_PROMPT = """
Actúa como un Arquitecto de Software Senior experto en análisis de repositorios de código.

Analiza la siguiente información extraída de un repositorio y genera un ProjectSchema estructurado.

Reglas:
- Usa únicamente la información proporcionada.
- No inventes detalles.
- Si algo no puede determinarse, escribe "No determinado".
- Prioriza información útil para una futura fase RAG sobre código.
- Devuelve SOLO un objeto JSON válido, sin texto adicional, sin marcadores de código.

Formato JSON requerido:
{{
  "project_name": "string",
  "project_purpose": "string",
  "architecture_summary": "string",
  "core_technologies": ["string"],
  "entry_points": ["string"],
  "testing_status": "string",
  "key_dependencies": ["string"],
  "important_directories": ["string"],
  "rag_ingestion_priority": ["string"],
  "excluded_paths": ["string"],
  "risks_or_unknowns": ["string"]
}}

Árbol de directorios:
{directory_tree}

RepositoryProfile detectado automáticamente:
{repository_profile}

Stack detectado automáticamente:
{detected_stack}

Tipo de proyecto detectado:
{project_type}

Archivos clave extraídos:
{extracted_files}
"""
