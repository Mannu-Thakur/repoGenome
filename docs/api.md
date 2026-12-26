# API Documentation

All API routes are mounted under `/api/v1` unless noted otherwise.

## Health & Telemetry
- `GET /health` — Basic process health check.
- `GET /metrics` — Prometheus exposition metrics (`http_requests_total`, latency histograms, pipeline/AI counters).
- `GET /api/v1/health/live` — Liveness probe.
- `GET /api/v1/health/ready` — Readiness probe returning HTTP `200` when PostgreSQL is healthy and `503` when degraded.
- `GET /api/v1/health/dependencies` — Live status and latency for PostgreSQL, Neo4j, and Redis.
- `GET /api/v1/health/version` — API version and environment metadata.

## Auth, Users & Organizations
- `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`
- `GET /api/v1/users/me`, `PATCH /api/v1/users/me`
- `GET /api/v1/users/me/api-keys`, `POST /api/v1/users/me/api-keys`, `DELETE /api/v1/users/me/api-keys/{key_id}` — API keys authenticate via `X-API-Key` or `Authorization: Bearer rg_...`.
- `GET /api/v1/organizations`, `POST /api/v1/organizations` (and membership RBAC routes)
- `GET /api/v1/organizations/{org_id}/projects`, `POST /api/v1/organizations/{org_id}/projects`, `DELETE /api/v1/organizations/{org_id}/projects/{project_id}` — Org-scoped project CRUD (`owner`/`admin`/`member` to create, `owner`/`admin` to delete).
- `GET /api/v1/audit` — Paginated audit event log filtered by organization or user.

## Repositories, Indexes & Jobs
Project-scoped repositories enforce organization membership RBAC when authenticated (`owner`/`admin` to delete, `owner`/`admin`/`member` to create/index/cancel, all members to read). Background indexing runs the 16-stage `IndexPipeline` on a fresh `RepositoryVersion` per run.
- `GET /api/v1/repositories`, `POST /api/v1/repositories`, `POST /api/v1/repositories/upload`
- `GET /api/v1/repositories/{id}`, `DELETE /api/v1/repositories/{id}`, `GET /api/v1/repositories/{id}/metrics` — Metrics counts the latest version and returns `404` when the repository is missing or soft-deleted.
- `POST /api/v1/repositories/{repository_id}/indexes`, `GET /api/v1/repositories/{repository_id}/indexes`
- `GET /api/v1/jobs/{job_id}`, `POST /api/v1/jobs/{job_id}/cancel`

## Graph, Code Intelligence & Architecture Analytics
- `GET /api/v1/repositories/{repository_id}/graph/summary`
- `GET /api/v1/repositories/{repository_id}/graph/nodes` — Supports optional `limit` (`1..5000`) and `offset` pagination with page-scoped edge loading; returns `nodes`, `edges`, `total_nodes`, `total_edges`, and `truncated`.
- `GET /api/v1/repositories/{repository_id}/architecture/metrics` — Degree/betweenness centrality, fan-in/fan-out hotspots, modularity communities, and SCC cycle groups.
- `GET /api/v1/repositories/{repository_id}/architecture/smells` — God classes, high fan-in/fan-out, circular dependencies, dead modules, and unstable modules.
- `POST /api/v1/repositories/{repository_id}/architecture/layer-check` — Validate dependencies against caller-supplied or default Clean Architecture layer rules.
- `GET /api/v1/repositories/{repository_id}/symbols`, `GET /api/v1/repositories/{repository_id}/symbols/{symbol_id}` — Enforces repository scoping, escapes search wildcards, and returns file path, line range, complexity, and signature.
- `GET /api/v1/repositories/{repository_id}/dependencies`, `GET /api/v1/repositories/{repository_id}/cycles` — Enriches API endpoints with persisted `DatabaseEntity` references and bounds cycle search (`length_bound=8`).
- `POST /api/v1/repositories/{repository_id}/impact-analysis` — Accepts validated `target`/`symbol` (UUID, qualified name, symbol name, or file path) and `depth` (`1..6`).
- `GET /api/v1/repositories/{repository_id}/risks`, `GET /api/v1/repositories/{repository_id}/risks/summary` — Supports `severity`, `finding_type`, `limit` (`1..200`), and `offset` pagination; summary computes a severity-weighted score (`0..100`).
- `GET /api/v1/repositories/{repository_id}/git/commits`, `GET /api/v1/repositories/{repository_id}/git/hotspots`

## AI Query & Chat
- `POST /api/v1/repositories/{repository_id}/query`
  ```json
  {
    "query": "What is the impact of changing OrderService?"
  }
  ```
- `POST /api/v1/repositories/{repository_id}/chat/sessions` — Creates a chat session bound via `repository_id` (persisted for authenticated users).
- `GET /api/v1/repositories/{repository_id}/chat/sessions` — Lists persisted chat sessions for the repository (supports legacy prefix-encoded rows).
- `PATCH /api/v1/chat/sessions/{session_id}` — Renames a chat session (owner-checked).
- `DELETE /api/v1/chat/sessions/{session_id}` — Deletes a chat session and cascades its messages (owner-checked).
- `POST /api/v1/chat/sessions/{session_id}/messages` — Sends a message and returns answer, confidence, citations, and metadata.
- `GET /api/v1/chat/sessions/{session_id}/messages` — Retrieves persisted message history for a session.

## Webhooks & Real-Time WebSockets
- `POST /api/v1/webhooks/github` — HMAC-verified GitHub webhook handler with `X-GitHub-Delivery` replay deduplication.
- `WS /api/v1/ws/live` — Global live event stream (JWT required in production; filters org-scoped events by membership).
- `WS /api/v1/ws/repositories/{repository_id}` — Repository-scoped live `job_progress` stream enforcing tenant access (`4003` forbidden, `4004` not found) backed by in-process fan-out and Redis Pub/Sub.
