# RepoGenome Architecture

## Overview
RepoGenome is an AI-powered software architecture intelligence platform that parses source repositories with Tree-sitter, persists relational metadata in PostgreSQL (with pgvector embeddings), models call/dependency topology in Neo4j, and delivers grounded LLM architecture reasoning.

## Subsystems
- **16-Stage Index Pipeline (`app/workers/pipelines/`)**: Fetches/clones sources, normalizes files, detects languages, parses ASTs, extracts symbols/imports/calls across all 6 languages (Tree-sitter ASTs with Python AST and comment-aware multi-language fallbacks), extracts APIs/DB entities/event channels/git history, builds the NetworkX + DB + Neo4j graph, detects smells & risks, generates embeddings, and finalizes via `JobStateMachine`.
- **Architecture Analytics (`app/analysis/architecture/` & `ArchitectureService`)**: Computes centrality, fan-in/fan-out, modularity communities, SCC cycles, architecture smells, and Clean Architecture layer boundary violations.
- **Grounded AI Subsystem (`app/ai/` & `AIService`)**: Classifies intent using structured LLM generation (OpenAI, Anthropic tool-use, Groq JSON mode) with dynamic regex heuristics; retrieves version-scoped graph, code, git, and pgvector evidence; enforces token budgets in `ContextBuilder`; validates claims in batched Neo4j queries with SQL fallback; calibrates confidence; and builds snippet-grounded citations.
- **Real-Time Streaming (`app/api/v1/ws.py` & `app/infrastructure/redis/pubsub.py`)**: `JobStateMachine` broadcasts standardized `job_progress` events via both in-process `ConnectionManager` and Redis Pub/Sub channels (`repo:{repository_id}`, `repo:live`, `job_updates:{job_id}`).
- **Observability & Hardening (`app/core/`)**: Exposes Prometheus metrics at `GET /metrics`, configures OpenTelemetry tracing on startup when enabled, returns HTTP `503` on degraded `/api/v1/health/ready`, and validates non-default secrets in production.

## Technology Stack
- **API**: FastAPI, Python 3.12
- **Databases**: PostgreSQL 16 + pgvector (relational & vector), Neo4j 5.24 (graph), Redis 7 (cache, broker, pub/sub)
- **Background Workers**: Celery (`index`, `ai`, `webhook` queues)
- **Frontend**: React 18, TypeScript, Vite, Cytoscape.js, Zustand


## Runtime data flow

~~~mermaid
flowchart TD
  Browser[React browser] --> API[FastAPI routes and middleware]
  API --> DB[(Relational metadata)]
  API --> Queue[Job scheduling and workers]
  Queue --> Source[Temporary repository workspace]
  Source --> Analysis[Parse, resolve, analyze]
  Analysis --> DB
  Analysis --> Graph[(Neo4j optional graph store)]
  API --> Retrieval[Scoped evidence retrieval]
  Retrieval --> AI[Optional LLM provider]
  Queue --> Events[Redis / WebSocket progress]
  Events --> Browser
~~~

The local preview uses SQLite and in-process fallback paths. Intended production dependencies require separate real-service validation. Database versions stage new analysis before publication. Uploaded archive sources are temporary; reindexing an archive requires a retained authorized source or another upload.
