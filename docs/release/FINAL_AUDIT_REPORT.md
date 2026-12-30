# RepoGenome expanded audit checkpoint

## Decision: NO-GO for unrestricted public launch

Scope: locally modified worktree based on HEAD 5613581e840f2e5e60282cdcbdd423a88c2bb575. Existing changes were retained and no commits/deployment were made. Evidence is from synthetic data and local SQLite; no live managed infrastructure was modified.

## Verified remediation

- Archive path portability, duplicate names, existing-file preservation and cumulative source limits.
- Staging now uses the same authentication and project-assignment requirements as production. SHA provenance records the actual checked-out Git revision; delayed webhook jobs reject a moving branch.
- Nested dotenv settings now honor file values and process overrides.
- Graph resolution distinguishes unrelated names and resolves Python submodules; same-line import bindings are retained; dependency-cycle discovery traverses SCCs.
- Graph UI defaults to grid on dense graphs, resolves path IDs and exact names before partial matches, respects edge direction, clears previous highlights and sends selected symbol identity to impact analysis.
- Updated Vite and related dependencies; package audit reported zero npm alerts after upgrade. Migrated build bundling config.
- Added migration 003 to reconcile PostgreSQL enum labels with ORM and percent-escaped Alembic URLs; offline SQL produced successfully. Live migration and restore remain unverified.
- Git hotspot analysis now walks bounded history in one call and tracks renames; mock regression plus actual local timing of 209 ms for 196 historical paths. Previous endpoint logs showed 11-12 s; timings differ in scope and are not a controlled load benchmark.

## Test status

222 backend tests passed in a full run. One additional Git regression passed separately in the final 26-case release-guard run. 35 frontend tests passed and both TypeScript and production build completed. Strict mypy passed for 250 backend source files. 34 golden graph cases passed (30 module fixtures and four call-edge fixtures, included in backend count). Coverage snapshot precedes the Git optimization. Ruff still reports style and annotation debt. See catalog, coverage report and testing plan for traceability.

The local soak stopped at 604.52 seconds with 601 requests and zero observed errors, p50 16ms, p95 47ms, p99 63ms. It did not reach 7,200 seconds, and is not evidence of sustained capacity. No load tiers, real provider tests, actual recovery drills, or formal compliance claims.

## Release gates

- Required coverage and lint gates have not been satisfied.
- Real PostgreSQL, Redis, Neo4j, Celery, container and deployment checks require an available runtime. Docker Desktop Linux engine unavailable.
- Python advisory audit not completed; npm advisory audit completed. SBOM and formal supply-chain disposition pending.
- Full 1,000-case target, two-hour soak, frontend field web vitals, manual accessibility, infrastructure egress/sandbox and backup/restore are not complete.
- See RISK_REGISTER.md and KNOWN_LIMITATIONS.md.

## Reproducibility

Use docs/testing/TEST_PLAN.md for commands. Initial and final test evidence was generated in local scratch; do not commit raw logs that could contain private metadata. Keep generated test cases, migration, browser runner, soak runner and audit documentation in the repository.


## Final browser and local-service checks

- Chromium 40/40 and WebKit 40/40 view/width smoke checks passed at 320, 390, 768, 1024 and 1440 px (8 views). Six automated Axe scans on selected mobile views returned no violations. These spot checks do not establish full WCAG conformance. Firefox did not return a completed result and is blocked.
- Live disposable account/organization/project, two-file ZIP indexing, graph (3 nodes, 3 edges), eight follow-up API reads and three grounded/fallback query responses succeeded. A separate authenticated browser harness reached an assertion failure, so that end-to-end scenario is not marked passed.
- Latest local API and frontend returned HTTP 200. Frontend proxy also responded 200.
- Frontend CycloneDX SBOM generated; backend SBOM and remote Python advisory lookup remain pending.
- 338 passing catalog entries include 223 backend tests (222 in the complete run plus one separately run new Git test), 35 frontend tests and 80 browser smoke scenarios. Distinct scenario types are reported separately; target of 1,000 executable cases is not achieved.

### Provisional readiness score

| Dimension | Awarded | Maximum |
|---|---:|---:|
| Functional/graph correctness | 13 | 15 |
| Access, repository and data controls | 10 | 20 |
| Real infrastructure and recovery verification | 4 | 20 |
| Coverage and CI gates | 7 | 15 |
| Frontend usability and browser checks | 12 | 15 |
| Operational, supply-chain and capacity evidence | 4 | 15 |
| Total | 50 | 100 |

This is a subjective engineering checkpoint using the stated evidence. Missing mandatory verification overrides the score. Public launch remains NO-GO.
