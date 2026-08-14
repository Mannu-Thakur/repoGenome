# RepoGenome

RepoGenome is an AI-powered software architecture intelligence platform. It parses and analyzes codebases using Tree-sitter parsers to build Abstract Syntax Trees (ASTs), Knowledge Graphs (Neo4j), and vector embeddings (pgvector). The system integrates these structures with LLM reasoning (OpenAI / Anthropic) to deliver insights into software architecture, symbol dependencies, risk areas, and impact analysis.

---

## 🏗️ Architecture & Services

The platform consists of a FastAPI backend, a React/Vite frontend, background Celery workers, and graph/vector databases.

```
                                  +-------------------+
                                  |  React Frontend   |
                                  | (Vite / Cytoscape)|
                                  +---------+---------+
                                            |
                                            v
+------------------+             +----------+----------+             +-------------------+
|  GitHub / Code   | <---------> |   FastAPI Backend   | <---------> |   LLM Providers   |
|   Repositories   |             |    (Port 8000)      |             | (OpenAI/Anthropic)|
+------------------+             +----------+----------+             +-------------------+
                                            |
             +------------------------------+------------------------------+
             |                              |                              |
  +----------v----------+        +----------v----------+        +----------v----------+
  | PostgreSQL + pgvector|       | Neo4j Graph Database|        | Redis & Celery Queues|
  |  (Relational Data)  |        | (Ports 7474 / 7687) |        | (index, ai, webhook)|
  +---------------------+        +---------------------+        +---------------------+
```

### Docker Compose Services (`backend/docker-compose.yml`)
- **`api`**: FastAPI application server on port `8000`.
- **`worker-index`**: Celery worker consuming from the `index` queue (concurrency 4).
- **`worker-ai`**: Celery worker consuming from the `ai` queue (concurrency 2).
- **`worker-webhook`**: Celery worker consuming from the `webhook` queue (concurrency 4).
- **`postgres`**: PostgreSQL 16 with `pgvector` extension.
- **`neo4j`**: Neo4j 5.24 Graph Database (HTTP port `7474`, Bolt port `7687`).
- **`redis`**: Redis 7 Alpine cache and message broker.
- **`prometheus`**: Prometheus metric collection on port `9090`.
- **`grafana`**: Grafana metrics dashboard on port `3000`.
- **`otel-collector`**: OpenTelemetry Collector Contrib.

---

## 🛠️ Technology Stack

### Backend (`backend/pyproject.toml`)
- **Language & Runtime**: Python 3.12
- **Framework**: FastAPI `0.115.0`, Uvicorn `0.30.6`
- **Database & Storage**: PostgreSQL (via `sqlalchemy[asyncio]` `2.0.35`, `asyncpg` `0.29.0`), Neo4j `5.24.0`, Redis `5.0.8`, pgvector `0.3.5`, Alembic `1.13.2`
- **Background Tasks**: Celery `5.4.0`
- **Code Parsing**: Tree-sitter (`python`, `javascript`, `typescript`, `java`, `go`, `cpp`)
- **LLM Integrations**: OpenAI SDK `1.51.0`, Anthropic SDK `0.34.2`
- **Telemetry & Monitoring**: OpenTelemetry SDK `1.27.0`, Prometheus Client `0.21.0`, Structlog `24.4.0`
- **Code Quality & Testing**: Pytest `8.3.3`, pytest-cov `5.0.0`, Ruff `0.6.9`, Mypy `1.11.2`

### Frontend (`frontend/package.json`)
- **Framework & Runtime**: React `18.3.1`, TypeScript `5.5.3`, Vite `5.4.1`
- **Graph Visualization**: Cytoscape.js `3.30.2` (`cytoscape-cose-bilkent`, `cytoscape-dagre`)
- **State & UI**: Zustand `4.5.5`, Lucide React `0.439.0`, TailwindCSS `4.3.3`

---

## 📂 Repository Structure

```
repoGenome/
├── backend/                  # FastAPI application & background workers
│   ├── app/                  # Application code (API, core, infrastructure, services, workers)
│   ├── docker/               # OpenTelemetry & Prometheus configuration files
│   ├── migrations/           # Alembic database migration scripts
│   ├── tests/                # Unit and integration tests
│   ├── Dockerfile            # Backend container definition
│   ├── docker-compose.yml    # Infrastructure service definition
│   └── pyproject.toml        # Python project configuration and dependencies
├── frontend/                 # React frontend application
│   ├── src/                  # Components, views, stores, API clients, and types
│   ├── package.json          # Frontend dependencies and scripts
│   └── vite.config.ts        # Vite configuration
├── docs/                     # Documentation files
│   ├── api.md
│   ├── architecture.md
│   └── deployment.md
├── k8s/                      # Kubernetes manifests
│   ├── api-deployment.yaml
│   ├── configmap.yaml
│   ├── hpa.yaml
│   ├── ingress.yaml
│   └── worker-deployment.yaml
├── .github/                  # GitHub workflows
└── .gitignore                # Git ignore rules
```

---

## 🔌 API Routes Summary (`backend/app/main.py`)

The FastAPI application registers the following router prefixes under `/api/v1`:
- `/health`: Health checks (`/health`, `/api/v1/health`)
- `/api/v1/auth`: User authentication
- `/api/v1/users`: User management
- `/api/v1/repositories`: Repository management
- `/api/v1/indexes`: Codebase indexing controls
- `/api/v1/jobs`: Background job tracking
- `/api/v1/graph`: Knowledge graph queries
- `/api/v1/symbols`: Symbol and AST extractions
- `/api/v1/dependencies`: Dependency graph analysis
- `/api/v1/impact`: Impact analysis & blast radius calculations
- `/api/v1/risks`: Code churn and risk calculations
- `/api/v1/git`: Git metadata and history analysis
- `/api/v1/webhooks`: GitHub webhook handler
- `/api/v1/ws`: WebSocket connections
- `/api/v1/chat`: AI chat interface

---

## 🚀 Getting Started

### Option 1: Running with Docker Compose (Recommended)

1. Navigate to the `backend` directory:
   ```bash
   cd backend
   ```
2. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
3. Start the services:
   ```bash
   docker-compose up -d
   ```
4. Verify the backend health endpoint:
   ```bash
   curl http://localhost:8000/health
   ```
   Interactive Swagger documentation is available at `http://localhost:8000/docs`.

### Option 2: Running Frontend Locally

1. Navigate to the `frontend` directory:
   ```bash
   cd frontend
   ```
2. Install Node dependencies:
   ```bash
   npm install
   ```
3. Start the Vite development server:
   ```bash
   npm run dev
   ```
   The application will run locally at `http://localhost:5173`.

---

## 🧪 Testing & Code Quality

### Backend
Run tests, linting, and type checking inside the `backend/` directory:
```bash
cd backend

# Run tests
pytest

# Run test coverage
pytest --cov=app

# Run linter
ruff check .

# Run type checker
mypy app/
```

### Frontend
Check TypeScript types and production build inside the `frontend/` directory:
```bash
cd frontend

# Run type checking
npm run lint

# Build production assets
npm run build
```
