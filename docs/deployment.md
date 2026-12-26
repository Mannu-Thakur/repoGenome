# Deployment

## Docker Images
- `backend/Dockerfile`: Multi-stage FastAPI runtime image (non-root `appuser`, includes `migrations/`).
- `backend/docker/worker.Dockerfile`: Multi-stage Celery worker image with `celery inspect ping` healthcheck.
- `frontend/Dockerfile` & `frontend/nginx.conf`: Multi-stage Vite build served by hardened Nginx with `/api/` and `/api/v1/ws/` proxy routes.

## Kubernetes
RepoGenome is deployed to Kubernetes using standard manifests in `k8s/`.

- `api-deployment.yaml`: FastAPI deployment with non-root `securityContext`, `startupProbe`, liveness/readiness probes, and workspace `emptyDir`.
- `worker-deployment.yaml`: Celery worker deployment with graceful termination, Celery ping `livenessProbe`, non-root `securityContext`, and workspace `emptyDir`.
- `service.yaml`: ClusterIP service exposing port `8000`.
- `ingress.yaml`: NGINX Ingress (`ingressClassName: nginx`) with WebSocket-safe timeouts and `500m` body size limit.
- `hpa.yaml`: Auto-scaling on CPU utilization.
- `configmap.yaml`: Injects runtime environment configuration including `REDIS_URL`, `NEO4J_URI`, `OTEL_ENDPOINT`, and `OTEL_SERVICE_NAME`.

## CI/CD
GitHub Actions is used for continuous integration, running linting (ruff), type-checking (mypy), backend tests (pytest), and frontend type-checking/build (`npm run lint`, `npm run build`).
