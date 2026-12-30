# Release and recovery runbook

1. Build with the pinned runtime versions. Run backend tests, mypy and Ruff, frontend tests/build, and review coverage and advisory results.
2. Before startup in staging, verify configured secret values privately, require explicit project assignments, enable infrastructure resource limits and restrict worker network access.
3. Create a backup and prove restoration in an isolated database. Apply Alembic migrations, verify the schema, then test CRUD and analysis jobs using synthetic repositories. Migration 003 cannot be downgraded in place; rollback requires a restored pre-upgrade backup.
4. Start services, check /health and /api/v1/health/ready, verify login and an authenticated project workflow. Check queue health and metrics, then assess traffic readiness.
5. On errors, correlate request IDs, inspect metrics, pause affected ingestion and route traffic away from unhealthy instances. Never include credentials or private repository content in incident reports.
6. Compare API latency, queue depth and failures with baseline. Run the documented soak and load tiers before publishing capacity claims.
7. If a release fails, stop new writes, restore the verified backup when necessary, switch back to the prior compatible image and validate data consistency before resuming writes.

Initial availability objective 99.9%, no measured availability guarantee. Recovery time and point objectives require owner approval and actual drills.
