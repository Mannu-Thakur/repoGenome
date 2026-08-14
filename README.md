# RepoGenome

**RepoGenome** is an AI-powered Software Architecture Intelligence Platform designed to parse, index, and analyze complex codebases. By constructing multi-dimensional Knowledge Graphs, Abstract Syntax Trees (ASTs), and deep semantic vector embeddings, RepoGenome gives engineering teams precise, contextual insights into codebase structure, dependencies, and architectural patterns.

---

## 🌟 Key Features

- 🧬 **Multi-Modal Codebase Indexing**: Synthesizes ASTs, dependency graphs, git history, and semantic vector embeddings for deep codebase understanding.
- 🕸️ **Knowledge Graph Querying (Neo4j)**: Maps relationships between modules, functions, classes, and services to visualize architectural dependencies.
- ⚡ **AI Architecture Subsystem**: Employs query planning and multi-retrieval reasoning with Large Language Models (LLMs) to answer complex architectural questions.
- 🔍 **Ground-Truth Verification Engine**: Validates LLM-generated architectural assertions against indexed AST and graph structures to eliminate hallucinations.
- 🎨 **Interactive Graph Visualization**: Web frontend built with React, Vite, TypeScript, and Cytoscape.js for exploring software graphs and dependency trees in real-time.
- 🚀 **Scalable Async Pipeline**: Distributed background workers using Celery and Redis to handle large repository parsing and embedding generation asynchronously.
- 🐳 **Production-Ready Orchestration**: Complete Docker Compose setup for local development and Kubernetes (k8s) manifests for cloud production deployment.

---

## 🏗️ System Architecture

```
                                  +-------------------+
                                  |   React Frontend  |
                                  | (Vite/Cytoscape)  |
                                  +---------+---------+
                                            |
                                            v
+------------------+             +----------+----------+             +-------------------+
|  GitHub / Code   | <---------> |   FastAPI Backend   | <---------> |   LLM Service     |
|   Repositories   |             +----------+----------+             |  (Reasoning Engine|
+------------------+                        |                        +-------------------+
                                            |
             +------------------------------+------------------------------+
             |                              |                              |
  +----------v----------+        +----------v----------+        +----------v----------+
  | PostgreSQL + Vector |        | Neo4j Graph Database |        | Redis & Celery Queue|
  | (Relational & Embed)|        |  (Knowledge Graph)  |        |  (Async Indexing)   |
  +---------------------+        +---------------------+        +---------------------+
```

---

## 🛠️ Technology Stack

### Backend
- **Framework**: Python 3.12, FastAPI (Async)
- **Database**: PostgreSQL (Relational & pgvector), Neo4j (Knowledge Graph)
- **Caching & Message Broker**: Redis, Celery
- **ORM / Migration**: SQLAlchemy Async, Alembic
- **Code Analysis**: Tree-sitter AST parsers, Pytest, Ruff, Mypy

### Frontend
- **Framework**: React 18, TypeScript, Vite
- **Graph Visualization**: Cytoscape.js (cose-bilkent, dagre)
- **State Management**: Zustand
- **Styling**: TailwindCSS, Lucide Icons

### DevOps & Infrastructure
- **Containers**: Docker & Docker Compose
- **Orchestration**: Kubernetes (k8s manifests & Helm ready)

---

## 📂 Project Structure

```
repoGenome/
├── backend/                  # FastAPI Python backend application
│   ├── app/                  # Application source code (API, core, DB, services)
│   ├── docker/               # Docker configuration & scripts
│   ├── migrations/           # Database migrations (Alembic)
│   ├── tests/                # Test suite (Pytest)
│   ├── Dockerfile            # Container definition
│   ├── docker-compose.yml    # Local multi-container infrastructure
│   └── pyproject.toml        # Dependencies and project metadata
├── frontend/                 # React + Vite frontend application
│   ├── src/                  # Components, state, styles, and graph views
│   ├── package.json          # Node.js dependencies and build scripts
│   └── vite.config.ts        # Vite configuration
├── docs/                     # Architectural & API documentation
│   ├── api.md
│   ├── architecture.md
│   └── deployment.md
└── k8s/                      # Kubernetes deployment manifests
```

---

## 🚀 Quick Start

### 1. Prerequisites
- [Docker](https://www.docker.com/) & Docker Compose
- [Node.js](https://nodejs.org/) (v18+) & [Python](https://www.python.org/) (v3.12+)

### 2. Environment Setup
Copy the example environment file in `backend/`:
```bash
cd backend
cp .env.example .env
```
Configure required keys in `.env` (e.g., database credentials, LLM API keys).

### 3. Launch via Docker Compose
Start the complete stack (PostgreSQL, Neo4j, Redis, FastAPI, Celery workers):
```bash
cd backend
docker-compose up -d --build
```
The FastAPI server will be available at `http://localhost:8000`.
- **API Docs (Swagger UI)**: `http://localhost:8000/docs`
- **Health Check**: `http://localhost:8000/health/live`

### 4. Running Frontend
In a new terminal window:
```bash
cd frontend
npm install
npm run dev
```
The frontend UI will be running at `http://localhost:5173`.

---

## 🧪 Testing & Code Quality

### Backend
Run test suite and static checks:
```bash
cd backend
pytest                             # Run test suite
pytest --cov=app                   # Coverage report
ruff check .                       # Linting
mypy app/                          # Type checking
```

### Frontend
Check TypeScript types and build:
```bash
cd frontend
npm run lint
npm run build
```

---

## 📜 License

Distributed under the MIT License. See `LICENSE` for more information.
