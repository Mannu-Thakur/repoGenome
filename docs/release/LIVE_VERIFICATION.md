# Live verification checkpoint (2026-12-31)

This checkpoint is not a public-launch approval. The live test used the actual public https://github.com/Mannu-Thakur/repoGenome repository at revision `5613581e840f2e5e60282cdcbdd423a88c2bb575`.

## Observed results

- 355 files indexed, 1,306 symbols and 1,766 graph edges from actual GitHub ingestion.
- Re-index persisted 20 genuine Git commits and exposed 25 history-based hotspots after clone cleanup. The real browser received 18 WebSocket job progress events, including completion.
- Actual HTTP registration, login, organization/project creation, repository ingestion, refresh and cross-account authorization passed on an isolated staging SQLite instance. An independent account received HTTP 403 on both graph and history requests. No real provider credentials or production user database were used.
- 223 backend and 35 frontend regression tests passed; frontend type check and production build passed. Unit regressions may use fixtures/mocks; the live scenario did not mock repository data or API responses.
- Offline PostgreSQL migration SQL generated successfully through migration 004; actual PostgreSQL migration remains unverified.
- Real Chromium and WebKit browser checks each passed graph, history and 11 responsive view checks before a test selector failed on a navigation button whose accessible name included a dynamic risk count. The selector was corrected; the final rerun was interrupted by workspace disconnection and is not marked passed.
- The live read-only soak last recorded 121 requests, all HTTP 200, over 240.97 seconds (p50 31 ms, p95 63 ms, p99 391 ms). The 7,200-second target was interrupted and is incomplete.

## Remaining gates

Production infrastructure (PostgreSQL, Redis, Neo4j, Celery) was unavailable; actual LLM/embedding provider credentials were not configured. Local SQLite and actual in-process job execution were used in development. Full responsive retest, two-hour soak, coverage/lint targets and enterprise acceptance remain outstanding. See the other release and test documents for earlier checkpoint scope. Do not treat this as production readiness.
