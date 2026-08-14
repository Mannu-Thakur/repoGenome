# Deployment

## Kubernetes
RepoGenome is deployed to Kubernetes using standard manifests.

- `api-deployment.yaml`: Deploys the FastAPI server.
- `worker-deployment.yaml`: Deploys Celery workers.
- `hpa.yaml`: Configures auto-scaling.
- `configmap.yaml`: Injects environment configuration.

## CI/CD
GitHub Actions is used for continuous integration, running linting, type-checking (mypy), and unit tests (pytest).
