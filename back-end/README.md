# Code Research Graph MVP v2.3.0

MVP para analizar repositorios de GitHub, generar un `ProjectSchema`, crear chunks de código, generar embeddings locales con FastEmbed, indexar en Qdrant y consultar el repositorio por API.

## Qué incluye esta versión

- Pipeline LangGraph de 9 pasos (validate → clone → extract → detect → schema → chunk → index → save).
- Generación de `ProjectSchema` vía LLM compatible con OpenAI.
- Smart Code Chunking: divide archivos por unidades lógicas (funciones, clases, endpoints, headings, secciones YAML/JSON).
- **Symbol-Aware Retrieval (nuevo en v2.2.1):** detecta símbolos de código en preguntas y prioriza chunks cuyo `symbol_name` coincide.
- **Ask Prompt Quality Fix (nuevo en v2.2.2):** prompt estructurado con reglas de uso de sources, detección de warnings, y formato de sources con metadata.
- **Entity distinction (nuevo en v2.2.3):** separa correctamente archivos de símbolos de código.
- **Repository Profile Detection (nuevo en v2.3.0):** detecta automáticamente el tipo de repositorio (python_api, nextjs_app, dotnet_api, flutter_app, monorepo, etc.) usando reglas determinísticas.
- Embeddings locales con FastEmbed (no requiere API key).
- Indexación vectorial en Qdrant.
- API REST con FastAPI + OpenAPI automático.
- **Nuevo en v2.1.1:** endpoints `/chunks` y `/files` para inspeccionar la ingesta.
- **Nuevo en v2.1.1:** respuesta enriquecida de `/ask` con fuentes detalladas.
- **Nuevo en v2.1.1:** reporte `PROJECT_REPORT.md` mejorado con métricas de ingesta.
- **Nuevo en v2.1.2:** file-aware retrieval + contexto global con `PROJECT_SCHEMA.json`.

## Arquitectura

```text
GitHub Repo URL
   ↓
LangGraph StateGraph
   ↓
validate_repo_url
   ↓
clone_repo
   ↓
extract_repo_tree (árbol corregido con jerarquía real)
   ↓
extract_key_files
   ↓
detect_project_type
   ↓
generate_project_schema usando CHAT_MODEL
   ↓
chunk_code
   ↓
FastEmbed local
   ↓
Qdrant
   ↓
save_artifacts (reporte enriquecido + validación OpenAPI opcional)
```

## Configuración

Copia el archivo de ejemplo:

```bash
cp .env.example .env
```

Edita `.env`:

```env
CHAT_BASE_URL=https://opencode.ai/zen/go/v1
CHAT_API_KEY=sk-tu-key
CHAT_MODEL=deepseek-v4-flash
CHAT_TEMPERATURE=0

EMBEDDING_PROVIDER=fastembed
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
EMBEDDING_DIMENSION=384

QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION=code_research_chunks
```

`EMBEDDING_MODEL=BAAI/bge-small-en-v1.5` se ejecuta localmente con FastEmbed. La primera ejecución descarga el modelo y luego queda cacheado. No requiere API key de OpenAI.

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

## Levantar Qdrant

```bash
docker compose up -d
```

Verificar:

```bash
curl http://localhost:6333/collections
```

## Ejecutar por CLI

```bash
python main.py https://github.com/owner/repo
```

Genera artefactos en:

```text
output/<repo>_<analysis_id>/
├── PROJECT_SCHEMA.json
├── PROJECT_REPORT.md
├── repo_tree.txt
└── extracted_files_summary.json
```

## Ejecutar API

```bash
uvicorn app.api:app --reload --host 0.0.0.0 --port 8000
```

### OpenAPI / Swagger

FastAPI genera documentación OpenAPI automáticamente:

| Interfaz | URL |
|----------|-----|
| Swagger UI | `http://localhost:8000/docs` |
| ReDoc | `http://localhost:8000/redoc` |
| OpenAPI JSON | `http://localhost:8000/openapi.json` |

## Endpoints

### Health

```http
GET /health
```

### Analizar e indexar repositorio

```http
POST /api/v1/repositories/analyze
Content-Type: application/json

{
  "repo_url": "https://github.com/owner/repo"
}
```

Respuesta:

```json
{
  "analysis_id": "abc123def456",
  "status": "completed",
  "repo_url": "https://github.com/owner/repo",
  "project_schema": {},
  "indexed_count": 25,
  "output_dir": "output/repo_abc123def456"
}
```

### Consultar análisis en memoria

```http
GET /api/v1/repositories/{analysis_id}
```

Nota: este endpoint lee el análisis guardado en memoria del proceso FastAPI actual. Los vectores sí quedan en Qdrant.

### Listar chunks indexados (nuevo en v2.1.1)

```http
GET /api/v1/repositories/{analysis_id}/chunks?limit=100&offset=0
```

Respuesta:

```json
{
  "analysis_id": "abc123def456",
  "count": 2,
  "chunks": [
    {
      "chunk_id": "abc123def456:src/main.py:0",
      "file_path": "src/main.py",
      "chunk_index": 0,
      "content_preview": "from fastapi import FastAPI...",
      "content_length": 1200
    }
  ]
}
```

### Listar archivos indexados (nuevo en v2.1.1)

```http
GET /api/v1/repositories/{analysis_id}/files
```

Respuesta:

```json
{
  "analysis_id": "abc123def456",
  "count": 2,
  "files": [
    {
      "file_path": "src/main.py",
      "chunks_count": 5
    },
    {
      "file_path": "tests/test_api.py",
      "chunks_count": 3
    }
  ]
}
```

### Buscar chunks semánticamente

```http
POST /api/v1/search
Content-Type: application/json

{
  "query": "Where is the API configured?",
  "analysis_id": "abc123def456",
  "limit": 5
}
```

### Preguntar al RAG

```http
POST /api/v1/ask
Content-Type: application/json

{
  "question": "How do I run the tests?",
  "analysis_id": "abc123def456",
  "limit": 6
}
```

Respuesta (mejorada en v2.1.2):

```json
{
  "question": "Revisa src/main.py y dime qué endpoints implementa",
  "analysis_id": "abc123def456",
  "answer": "El archivo src/main.py implementa los siguientes endpoints...",
  "sources": [
    {
      "file_path": "src/main.py",
      "chunk_id": "abc:src/main.py:0",
      "score": 0.72,
      "reranked_score": 1.44,
      "source_type": "code",
      "chunk_index": 0,
      "match_reason": "explicit_file_path_match",
      "content_preview": "from fastapi import FastAPI"
    }
  ]
}
```

> **Nota:** Si la pregunta menciona un archivo como `src/main.py`, el sistema detecta automáticamente la referencia y prioriza los chunks de ese archivo, asignando un `reranked_score` más alto y un `match_reason` de `explicit_file_path_match` o `filename_match`.

### File-aware retrieval (nuevo en v2.1.2)

Cuando haces una pregunta que menciona un archivo específico, el sistema:

1. **Detecta** rutas como `src/main.py`, `tests/test_api.py` o nombres como `openapi.yaml` en la pregunta.
2. **Re-ordena** los resultados de Qdrant para priorizar chunks cuyo `file_path` coincida.
3. **Asigna** `reranked_score` (score * 2.0 para match exacto, * 1.5 para filename match).
4. **Clasifica** cada source con `source_type` (code, test, doc, config, schema, report, unknown).
5. **Agrega** `match_reason` (explicit_file_path_match, filename_match, semantic_match).

Ejemplo de pregunta con referencia a archivo:

```http
POST /api/v1/ask
Content-Type: application/json

{
  "question": "Revisa src/main.py y dime qué endpoints implementa",
  "analysis_id": "abc123def456",
  "limit": 6
}
```

### Contexto global con ProjectSchema

Internamente, `/ask` también carga el `PROJECT_SCHEMA.json` del análisis (si existe) y lo usa como contexto global antes de los chunks. Esto permite responder preguntas arquitectónicas generales como:

> "Cuál es la arquitectura general del proyecto"

Incluso si ningún chunk contiene esa información exacta, el schema proporciona el resumen necesario.

## Symbol-Aware Retrieval (nuevo en v2.2.1)

El sistema detecta automáticamente símbolos de código en las preguntas (snake_case, camelCase, PascalCase, dotted names) y prioriza chunks cuyo `symbol_name` coincida exactamente.

### Regla fundamental

**Un chunk con `symbol_name` exactamente igual al símbolo consultado siempre aparece antes que cualquier otro tipo de coincidencia.**

Esto significa que si el usuario pregunta por un símbolo y existe un chunk que define ese símbolo exacto, ese chunk es siempre el primero, incluso si:
- el archivo donde está definido no se mencionó explícitamente
- otros chunks lo mencionan en su contenido
- otros chunks tienen nombres similares (ej: `test_SampleFunction` no supera a `SampleFunction`)
- hay coincidencia de ruta de archivo en otros chunks

### Detección de símbolos

Funciona con cualquier naming convention:

- **snake_case:** `sample_function`, `get_user_by_id`, `_build_cache`
- **camelCase:** `getUserById`, `createTask`, `fetchData`
- **PascalCase:** `UserService`, `SampleFunction`, `ExampleClass`
- **Dotted namespaces:** `module.SampleFunction`, `app.ExampleClass`
- **Private:** `_private_method`, `_internalHelper`

También detecta símbolos entre backticks (\`SampleFunction\`), comillas ("getUserById"), seguidos de paréntesis (`calculateTotal()`) o precedidos por palabras clave (*function*, *class*, *método*, *endpoint*).

### Prioridad de matching (estricta)

| Prioridad | match_reason | Condición |
|-----------|-------------|-----------|
| 1 | `symbol_name_exact_match` | source_type en code/test/doc/config |
| 2 | `symbol_name_exact_match` | otros source_type |
| 3 | `explicit_file_path_match` | ruta exacta mencionada |
| 4 | `filename_match` | nombre de archivo mencionado |
| 5 | `symbol_name_case_insensitive_match` | diferencia de mayúsculas |
| 6 | `symbol_name_partial_match` | coincidencia parcial |
| 7 | `semantic_match` | solo similitud vectorial |

**Importante:** La prioridad 1 y 2 (symbol exact) siempre están antes que 3-7. Un chunk con `symbol_name_exact_match` siempre gana sobre cualquier `explicit_file_path_match`, `filename_match` o `semantic_match`, independientemente del score original.

### Ejemplos de preguntas

```text
"Explain SampleFunction and what lines it is on."
→ Prioriza chunk con symbol_name="SampleFunction", devuelve start_line y end_line

"Describe ExampleClass and its methods."
→ Prioriza chunk con symbol_name="ExampleClass"

"What does the method sampleMethod do?"
→ Prioriza chunk con symbol_name="sampleMethod"
```

Si no existe metadata de símbolos (chunks de análisis previos), el sistema degrada gracefulmente a búsqueda semántica.

### Ejemplo de respuesta /search

```json
{
  "query": "Explain SampleFunction",
  "results_count": 2,
  "results": [
    {
      "file_path": "src/lib.py",
      "symbol_name": "SampleFunction",
      "symbol_type": "function",
      "start_line": 10,
      "end_line": 25,
      "score": 0.72,
      "reranked_score": 5.72,
      "match_reason": "symbol_name_exact_match",
      "content_preview": "def SampleFunction():"
    },
    {
      "file_path": "src/tests.py",
      "symbol_name": "test_SampleFunction",
      "symbol_type": "test_function",
      "start_line": 30,
      "end_line": 38,
      "score": 0.85,
      "reranked_score": 3.85,
      "match_reason": "symbol_name_partial_match",
      "content_preview": "def test_SampleFunction():"
    }
  ]
}
```

En este ejemplo, `SampleFunction` aparece primero porque es `symbol_name_exact_match`, aunque su score original (0.72) es menor que el del test (0.85). El test `test_SampleFunction` queda segundo como `symbol_name_partial_match`.

## Smart Code Chunking (nuevo en v2.2.0)

Los archivos ahora se dividen en chunks basados en su estructura lógica, no solo por tamaño.

### Python (AST)

Usa `ast` de Python estándar para detectar:

- `imports` — bloques de imports
- `function` — funciones definidas con `def`
- `class` — clases
- `fastapi_endpoint` — funciones decoradas con `@app.get`, `@router.post`, etc.
- `test_function` — funciones con nombre `test_*`

Metadata en Qdrant:

```json
{
  "language": "python",
  "symbol_name": "to_roman",
  "symbol_type": "function",
  "start_line": 12,
  "end_line": 35
}
```

### Markdown

Divide por headings (`#`, `##`, `###`). Cada heading y su contenido forman un chunk.

### YAML / YML

Divide por claves top-level (column 0). Detecta secciones OpenAPI como `paths`, `components`, `info`, `servers`.

### JSON

Divide por claves top-level. Prioriza `scripts`, `dependencies`, `devDependencies` en `package.json`.

### Fallback genérico

Para cualquier archivo no soportado, se usa chunking por tamaño máximo (`MAX_CHUNK_CHARS=2500`) con overlap de líneas.

### Metadata en Qdrant

Cada chunk almacena en Qdrant:

| Campo | Tipo | Ejemplo |
|-------|------|---------|
| `analysis_id` | string | `abc123` |
| `chunk_id` | string | `abc123:src/roman.py:1` |
| `path` | string | `src/roman.py` |
| `content` | string | `def to_roman(...)` |
| `source_type` | string | `code`, `test`, `doc`, `config` |
| `language` | string | `python`, `markdown`, `yaml`, `json` |
| `chunk_index` | int | `1` |
| `symbol_name` | string | `to_roman` |
| `symbol_type` | string | `function`, `class`, `test_function`, `fastapi_endpoint`, `markdown_section` |
| `start_line` | int | `12` |
| `end_line` | int | `35` |

### Sources enriquecidas en `/ask` y `/search`

```json
{
  "file_path": "src/roman.py",
  "chunk_id": "abc:src/roman.py:1",
  "score": 0.82,
  "reranked_score": 1.15,
  "source_type": "code",
  "language": "python",
  "chunk_index": 1,
  "symbol_name": "to_roman",
  "symbol_type": "function",
  "start_line": 12,
  "end_line": 35,
  "match_reason": "explicit_file_path_match",
  "content_preview": "def to_roman(number: int) -> str:"
}
```

### File-aware retrieval con símbolos

Además de rutas de archivo, el re-ranking ahora reconoce nombres de funciones, clases o métodos mencionados en la pregunta:

```text
Pregunta: "Explica la función to_roman"
→ Prioriza chunks con symbol_name="to_roman"

Pregunta: "Qué endpoints FastAPI implementa main.py"
→ Prioriza chunks con symbol_type="fastapi_endpoint"

Pregunta: "Qué tests validan números inválidos"
→ Prioriza chunks en tests/ con symbol_type="test_function"
```

## Repository Profile Detection (nuevo en v2.3.0)

El sistema detecta automáticamente el tipo de repositorio antes de analizarlo en profundidad.

### Perfiles soportados

| Perfil | Descripción |
|--------|-------------|
| `python_library` | Proyecto Python sin servidor web |
| `python_api` | API Python (FastAPI, Flask, Django) |
| `python_cli` | CLI Python (argparse, typer, click) |
| `nextjs_app` | Aplicación Next.js |
| `react_app` | Aplicación React (Vite, CRA) |
| `angular_app` | Aplicación Angular |
| `vue_app` | Aplicación Vue |
| `node_api` | API Node.js (Express, Fastify, NestJS) |
| `dotnet_api` | API .NET / ASP.NET Core |
| `java_spring` | Aplicación Spring Boot |
| `flutter_app` | Aplicación Flutter |
| `go_service` | Servicio Go |
| `php_laravel` | Aplicación Laravel |
| `ruby_rails` | Aplicación Ruby on Rails |
| `monorepo` | Monorepo con múltiples apps/packages |
| `docs_only` | Solo documentación |
| `unknown` | No se pudo determinar |

### Artefactos generados

`REPOSITORY_PROFILE.json` en el directorio de salida:

```json
{
  "profile_type": "nextjs_app",
  "confidence": 0.92,
  "detected_languages": ["TypeScript", "JavaScript"],
  "detected_frameworks": ["Next.js", "React"],
  "package_managers": ["npm"],
  "detection_reasons": [
    "Found package.json with next dependency",
    "Found app directory"
  ]
}
```

### Sección en PROJECT_REPORT.md

```markdown
## Repository Profile

- Profile type: nextjs_app
- Confidence: 0.92
- Languages:
  - TypeScript
- Frameworks:
  - Next.js
  - React
- Detection reasons:
  - Found package.json with next dependency
  - Found next.config.ts
  - Found src/app directory
```

### Endpoint

```
GET /api/v1/repositories/{analysis_id}/profile
```

### Pipeline actualizado

El grafo LangGraph ahora incluye el nodo `detect_repository_profile` entre `extract_key_files` y `detect_project_type`.

## Ask Warnings (nuevo en v2.2.2)

El endpoint `/ask` ahora incluye un campo `warnings` que informa sobre limitaciones del contexto recuperado.

### Campos

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `type` | string | `missing_requested_file`, `missing_requested_symbol`, `missing_line_metadata`, `schema_only_answer` |
| `message` | string | Descripción del warning |
| `value` | string? | Valor asociado (archivo, símbolo) |

### Ejemplo: respuesta exitosa

```json
{
  "question": "Explain SampleFunction and what lines it is on.",
  "analysis_id": "abc123",
  "answer": "SampleFunction is defined in `src/lib.py`, lines 10-25...",
  "sources": [
    {
      "file_path": "src/lib.py",
      "symbol_name": "SampleFunction",
      "start_line": 10,
      "end_line": 25,
      "match_reason": "symbol_name_exact_match"
    }
  ],
  "warnings": []
}
```

### Ejemplo: con warnings

```json
{
  "question": "Revisa openapi.yaml y dime la función SomeFunction",
  "analysis_id": "abc123",
  "answer": "I could not find the requested file or symbol in the indexed sources.",
  "sources": [],
  "warnings": [
    {
      "type": "missing_requested_file",
      "message": "Requested file was not found in retrieved sources.",
      "value": "openapi.yaml"
    },
    {
      "type": "missing_requested_symbol",
      "message": "Requested symbol was not found with an exact or strong match.",
      "value": "SomeFunction"
    }
  ]
}
```

## Validación OpenAPI opcional

Si el repositorio contiene un archivo `openapi.yaml`, `openapi.yml` o `openapi.json`, el sistema intentará:

- Leer las rutas declaradas en el spec.
- Detectar rutas en el código (`@app.get`, `@router.post`, etc.).
- Comparar ambas listas.
- Agregar advertencias al `PROJECT_REPORT.md`.

Esto no interrumpe la ingesta y solo agrega valor informativo.

## Notas técnicas

- Qdrant se crea con dimensión `384`, compatible con `BAAI/bge-small-en-v1.5`.
- Si cambias a otro modelo FastEmbed, debes actualizar `EMBEDDING_DIMENSION` y recrear la colección.
- Esta versión usa clonación shallow `git clone --depth 1`.
- Se excluyen carpetas pesadas como `.git`, `node_modules`, `dist`, `build`, `.venv`, `__pycache__`, `.next`, `coverage`, `bin`, `obj`.
- El árbol de directorios ahora usa renderizado recursivo con `├──`/`└──` correctos y prefijos de continuación precisos.
- Los endpoints `/chunks` y `/files` consultan Qdrant directamente usando `scroll` con filtro por `analysis_id`.
- FastEmbed ejecuta embeddings 100% locales. No se envía código a servicios externos de embeddings.
- **File-aware retrieval:** las preguntas se analizan en busca de rutas de archivo (`src/main.py`, `tests/test_api.py`) y nombres de archivo (`openapi.yaml`, `main.py`). Los resultados se re-ordena para priorizar chunks coincidentes.
- **Contexto global:** `/ask` carga `PROJECT_SCHEMA.json` y `PROJECT_REPORT.md` del análisis (si existen) y los inyecta como contexto antes de los chunks recuperados.
- **Clasificación de sources:** cada chunk se clasifica como `code`, `test`, `doc`, `config`, `schema`, `report` o `unknown` según su ruta y extensión.

## Tests

```bash
python -m pytest -q
```

## Limitaciones del MVP

- Solo soporta repos públicos de GitHub.
- El análisis se ejecuta de forma síncrona.
- El historial de análisis en `/api/v1/repositories/{analysis_id}` se guarda en memoria, no en base relacional.
- No incluye autenticación de API.
- No incluye worker background.
