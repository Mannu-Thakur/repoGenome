# Known limitations and release gate

- PostgreSQL, Redis, Neo4j, Celery, containers and Kubernetes require integration testing with disposable services. Offline migration SQL generation does not prove execution. Migration 003 is forward-only and rollback requires a verified backup.
- No public deployment or billing changes were performed. Local preview is an isolated development instance, where shared demo repositories are allowed. Staging and production require authentication and project assignment; earlier unscoped records require administrative assignment.
- Git clones require standard HTTPS without redirects or recursive submodules. Production network egress, worker isolation, global quotas and clone-size enforcement before checkout require further verification.
- Static dependency analysis is partial, particularly runtime dispatch, package metadata aliases, inferred relationships and language-specific rules.
- No claim of ASVS/WCAG certification or complete security verification. Python ecosystem advisory lookup was not completed.
- Coverage, lint, sustained load, 2-hour soak, real backups/restoration, manual accessibility checks, production monitoring and cost verification remain gates.
