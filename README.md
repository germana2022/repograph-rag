# Code Research AI Project

Sistema RAG (Retrieval-Augmented Generation) para analizar repositorios de GitHub, indexar su código fuente con embeddings vectoriales y responder preguntas sobre él mediante lenguaje natural.

## Estructura del proyecto

```
aiproject/
├── back-end/                  # API Python + pipeline RAG
│   ├── app/
│   │   ├── api.py             # FastAPI (14 endpoints)
│   │   ├── graph.py           # LangGraph pipeline stateful
│   │   ├── state.py           # Estado compartido del pipeline
│   │   ├── schemas.py         # Schemas Pydantic
│   │   ├── models.py          # Modelos de datos
│   │   ├── config.py          # Configuración por entorno
│   │   ├── qa.py              # Lógica RAG (ask, search)
│   │   ├── repository_index.py# Índice JSON de repositorios
│   │   ├── nodes/             # 10 nodos LangGraph
│   │   ├── services/          # Servicios (vector_store, chunking, etc.)
│   │   └── prompts/           # Prompts para LLM
│   ├── tests/                 # 15 archivos de test (pytest)
│   ├── main.py                # CLI entry point
│   ├── requirements.txt
│   └── docker-compose.yml     # Qdrant vector DB
│
├── front-end/                 # Next.js 15 UI
│   ├── src/
│   │   ├── app/               # App Router (pages + API routes)
│   │   │   ├── page.tsx       # Home → redirección
│   │   │   ├── layout.tsx
│   │   │   ├── login/         # Página de login
│   │   │   ├── (app)/         # Route group protegido
│   │   │   │   ├── dashboard/
│   │   │   │   ├── repositories/new/
│   │   │   │   └── repositories/[id]/chat/
│   │   │   └── api/           # BFF (Backend For Frontend)
│   │   │       ├── auth/login|logout
│   │   │       └── repositories/process|[id]/chat|[id]
│   │   ├── components/        # Componentes React
│   │   │   ├── ChatClient.tsx
│   │   │   ├── LoginForm.tsx
│   │   │   ├── LogoutButton.tsx
│   │   │   ├── AddRepositoryForm.tsx
│   │   │   └── DeleteRepositoryButton.tsx
│   │   └── lib/               # Utilidades
│   │       ├── auth.ts        # JWT sessions
│   │       ├── backend.ts     # Cliente HTTP hacia back-end Python
│   │       ├── format.ts      # Formateo
│   │       └── prisma.ts      # PrismaClient singleton
│   ├── prisma/
│   │   ├── schema.prisma      # SQLite (3 modelos)
│   │   └── dev.db
│   ├── package.json
│   └── tsconfig.json
│
├── .gitignore
└── README.md
```

## Stack tecnológico

### Back-end

| Capa | Tecnología |
|------|-----------|
| Framework API | FastAPI + Uvicorn |
| Pipeline | LangGraph (grafo stateful de 10 nodos) |
| LLM | langchain-openai (compatible OpenAI/DeepSeek) |
| Embeddings | FastEmbed (locales, BAAI/bge-small-en-v1.5, dim 384) |
| Vector DB | Qdrant |
| Validación | Pydantic v2 |
| Git | GitPython |

### Front-end

| Capa | Tecnología |
|------|-----------|
| Framework | Next.js 15 (App Router) |
| UI | React 19 |
| Lenguaje | TypeScript 5.8 |
| BD Local | SQLite + Prisma ORM |
| Auth | JWT (jose) + cookies httpOnly |
| Validación | Zod |

## Arquitectura

### Pipeline RAG (back-end)

```
GitHub URL / Ruta local
    │
    ▼
┌──────────────────────────────────────────┐
│          LangGraph StateGraph            │
│                                          │
│  1. validate_repo_url                    │
│  2. clone_repo (shallow --depth 1)       │
│  3. extract_repo_tree (árbol ASCII)      │
│  4. extract_key_files (máx 40, 12KB c/u)│
│  5. detect_repository_profile (17 tipos) │
│  6. detect_project_type (legacy)         │
│  7. generate_project_schema (LLM → JSON) │
│  8. chunk_code (smart chunking x lenguaje)│
│  9. index_chunks (FastEmbed → Qdrant)    │
│ 10. save_artifacts (reporte + validación) │
└──────────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────────┐
│              RAG Query                   │
│                                          │
│  POST /api/v1/ask                        │
│  → búsqueda semántica en Qdrant          │
│  → re-ranking file-aware + symbol-aware  │
│  → respuesta LLM con contexto            │
└──────────────────────────────────────────┘
```

### Arquitectura LangGraph + LangChain

El backend combina **LangGraph** para orquestación stateful del pipeline y **LangChain (langchain-openai)** como abstracción LLM:

**LangGraph — Pipeline de análisis (lineal, 10 nodos)**

```
StateGraph[CodeResearchState]   ← TypedDict con todos los campos del pipeline
    │
    ├── validate_repo_url        → valida URL git
    ├── clone_repo               → git clone --depth 1
    ├── extract_repo_tree        → árbol ASCII del repo
    ├── extract_key_files        → hasta 40 archivos clave (12KB c/u)
    ├── detect_repository_profile→ heurísticas (17 perfiles)
    ├── detect_project_type      → detección legacy
    ├── generate_project_schema  → LLM genera JSON estructurado
    ├── chunk_code               → chunkers por lenguaje (AST/reglas)
    ├── index_chunks             → FastEmbed → Qdrant
    └── save_artifacts           → reporte + validación
```

- Definido en `app/graph.py`: 10 nodos lineales con `StateGraph(CodeResearchState)`.
- `CodeResearchState` (TypedDict en `app/state.py`) es el contrato compartido entre nodos.
- Se compila con `graph.compile()` y se invoca con `app.invoke(initial_state)`.
- Cada nodo recibe el estado completo y devuelve un sub-dict que se mergea automáticamente.

**LangChain — Abstracción LLM (ChatOpenAI)**

```
build_chat_model() → ChatOpenAI(model, api_key, base_url, temperature)
```

- Centralizado en `app/services/llm_factory.py`.
- Configurable via env vars (`CHAT_BASE_URL`, `CHAT_API_KEY`, `CHAT_MODEL`, `CHAT_TEMPERATURE`).
- Compatible con cualquier API OpenAI (DeepSeek, OpenAI, vLLM, Ollama, etc.).

**Integración: LLM dentro del pipeline + QA**

```
Pipeline (LangGraph)
    │
    └── node: generate_project_schema.py
            └── build_chat_model() → llm.invoke(prompt) → JSON estructurado

QA (langchain-openay, fuera del grafo)
    │
    └── qa.py
            ├── búsqueda semántica Qdrant
            ├── re-ranking file-aware + symbol-aware  
            └── build_chat_model() → llm.invoke(prompt) → respuesta con contexto
```

- `generate_project_schema_node` usa el LLM dentro del grafo para transformar archivos extraídos en un `ProjectSchema` JSON.
- `ask_code()` en `qa.py` usa el mismo LLM fuera del grafo para responder preguntas con RAG.
- No se usa `langchain_community` ni `langgraph_*`. LangChain se limita a su rol de wrapper LLM; LangGraph orquesta el pipeline.

### Front-end (BFF pattern)

```
Navegador                     Next.js API Routes              Backend Python
    │                              │                              │
    ├── POST /login ──────────────►│                              │
    │◄──── cookie httpOnly ────────┤                              │
    │                              │                              │
    ├── POST /repositories/process─►── requireSession() ─────────► POST /api/v1/repositories/analyze
    │                              │── guarda en SQLite           │
    │◄──── response ───────────────┤                              │
    │                              │                              │
    ├── POST /repositories/[id]/chat─► requireSession() ─────────► POST /api/v1/ask
    │                              │── guarda mensajes SQLite     │
    │◄──── response ───────────────┤                              │
```

El front-end nunca expone URLs del backend al cliente. Todas las llamadas pasan por API Routes de Next.js que validan auth, orquestan persistencia y llaman al backend.

## Requisitos

- **Python 3.11+**
- **Node.js 18+**
- **Docker** (para Qdrant)
- **Git**

## Instalación

### 1. Clonar el repositorio

```bash
git clone <repo-url>
cd aiproject
```

### 2. Back-end

```bash
cd back-end

# Entorno virtual
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

# Dependencias
pip install -r requirements.txt

# Configuración
cp .env.example .env
# Editar .env con API key y modelo deseado

# Levantar Qdrant
docker compose up -d

# Iniciar API
uvicorn app.api:app --reload --host 0.0.0.0 --port 8000
```

### 3. Front-end

```bash
cd front-end

# Dependencias
npm install

# Configuración
cp .env.example .env

# Base de datos SQLite
npm run db:generate
npm run db:push

# Iniciar dev server
npm run dev
```

Abrir `http://localhost:3000`

## Uso

### Login demo

```
Usuario: admin
Contraseña: Admin123!
```

### Flujo básico

1. Iniciar sesión
2. Ir a **Agregar repositorio** → ingresar nombre y URL de GitHub
3. Esperar a que el backend analice e indexe
4. Abrir el **chat** del repositorio para hacer preguntas

### Ejemplo de preguntas

- "¿Cuál es la arquitectura general del proyecto?"
- "Explica la función `main` y qué parámetros recibe"
- "¿Qué endpoints tiene la API?"
- "¿Cómo se ejecutan los tests?"

## Endpoints de la API

### Back-end (FastAPI) — `http://localhost:8000`

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/health` | Health check |
| `GET` | `/api/v1/repositories` | Listar repos indexados |
| `POST` | `/api/v1/repositories/analyze` | Analizar repo GitHub |
| `POST` | `/api/v1/repositories/analyze-path` | Analizar ruta local |
| `DELETE` | `/api/v1/repositories/{id}` | Eliminar análisis |
| `GET` | `/api/v1/repositories/{id}` | Obtener análisis |
| `GET` | `/api/v1/repositories/{id}/profile` | Perfil del repo |
| `GET` | `/api/v1/repositories/{id}/chunks` | Listar chunks |
| `GET` | `/api/v1/repositories/{id}/files` | Listar archivos |
| `POST` | `/api/v1/search` | Búsqueda semántica |
| `POST` | `/api/v1/ask` | Pregunta RAG |

Swagger UI: `http://localhost:8000/docs`

## Tests

```bash
# Back-end
cd back-end
python -m pytest -q

# Front-end (no implementados aún)
```

## Chunking inteligente

El back-end divide archivos por unidades lógicas según el lenguaje:

| Lenguaje | Estrategia |
|----------|-----------|
| Python | AST real: funciones, clases, endpoints FastAPI, imports, tests |
| TypeScript/JS | Funciones, clases, exports |
| C# | Regiones, namespaces, clases |
| Java | Clases, métodos |
| Go | Funciones, tipos, structs |
| Dart | Clases, funciones |
| Markdown | Headings (`#`, `##`, `###`) |
| YAML | Claves top-level |
| JSON | Claves top-level |

## Variables de entorno

### Back-end (`.env`)

| Variable | Default | Descripción |
|----------|---------|-------------|
| `CHAT_BASE_URL` | — | URL base del LLM (OpenAI compatible) |
| `CHAT_API_KEY` | — | API key |
| `CHAT_MODEL` | — | Modelo a usar |
| `CHAT_TEMPERATURE` | `0` | Temperatura del modelo |
| `EMBEDDING_PROVIDER` | `fastembed` | Proveedor de embeddings |
| `EMBEDDING_MODEL` | `BAAI/bge-small-en-v1.5` | Modelo de embeddings |
| `EMBEDDING_DIMENSION` | `384` | Dimensión del vector |
| `QDRANT_URL` | `http://localhost:6333` | URL de Qdrant |
| `QDRANT_COLLECTION` | `code_research_chunks` | Colección Qdrant |

### Front-end (`.env`)

| Variable | Default | Descripción |
|----------|---------|-------------|
| `BACKEND_API_BASE_URL` | `http://localhost:8000` | URL del backend Python |
| `JWT_SECRET` | `demo-secret-change-in-production` | Clave para firmar JWT |
| `DEMO_USERNAME` | `admin` | Usuario demo |
| `DEMO_PASSWORD` | `Admin123!` | Contraseña demo |

## Limitaciones

- **Análisis síncrono**: el pipeline de análisis bloquea hasta terminar. Sin workers background ni colas.
- **Estado en memoria**: el backend guarda análisis en un dict volátil. Los vectores persisten en Qdrant, pero el estado del análisis se pierde al reiniciar.
- **Sin autenticación en API**: el backend no tiene API keys ni rate limiting.
- **Sin tests en front-end**: no hay setup de testing para el front-end.
- **Demo user hardcodeado**: solo permite un usuario configurado por env vars.
- **Shallow clone**: usa `git --depth 1`, no trae historial de commits.
