# Verification strategy and test plan

The release brief targets 1,000 meaningful cases across 35 categories. Each case has one primary category; cross-references do not increase counts.

| Category | Target | Evidence / next action |
|---|---:|---|
| Unit | 150 | pytest / node test |
| Integration | 60 | disposable SQLite; real services pending |
| End-to-end | 40 | local archive, graph, account and chat journeys |
| API | 50 | ASGI / live HTTP |
| API contract | 20 | OpenAPI snapshot and schema |
| Regression | 40 | release guards |
| Boundary | 25 | file counts, source budget, pagination |
| Negative | 25 | validation and unavailability |
| Property-based | 20 | deterministic graphs; generated properties pending |
| Fuzz | 20 | parser fixtures; campaign pending |
| OWASP application | 40 | existing controls; assessment pending |
| Authentication/session | 25 | token and account lifecycle |
| Authorization | 30 | project/organization roles |
| Ingestion | 35 | synthetic archives and Git contracts |
| API abuse prevention | 25 | request budgets and quotas |
| Supply chain | 15 | package audits and inventory |
| Secrets/config | 15 | configuration precedence |
| AI safety | 15 | bounded inputs, scope, fallback |
| AST parsing | 40 | language fixtures |
| Dependency graphs | 40 | module and call fixtures |
| Repository/language detection | 30 | synthetic repositories |
| Grounding | 20 | citations and failure paths |
| Cache/version | 20 | replay, snapshots and cache |
| Load | 10 | staged benchmarks pending |
| Stress/spike | 10 | isolated staging pending |
| Soak | 10 | 2h target, interrupted initial run |
| Concurrency | 15 | isolated race scenarios |
| Fault injection | 15 | mock failures and staging |
| Database/recovery | 15 | migrations, backup restore |
| Infrastructure | 15 | compose, k8s and live services |
| UI interaction | 35 | frontend tests and browser |
| Responsive/cross-browser | 25 | 3 engines x 5 widths x 8 views |
| Accessibility | 20 | Axe automated scans; manual assistive technology pending |
| Visual regression | 15 | baseline comparison pending |
| User journeys | 15 | guest and authenticated workflows |

## Reproduction

- Backend: Python 3.12, pip install -e ".[dev]" in backend. Set DATABASE_URL to disposable SQLite, APP_ENV=development, clear provider credentials and REDIS_URL, disable OTEL. Run pytest -q --cov=app --cov-branch --cov-report=json --junit-xml=pytest.xml; mypy app; ruff check app tests.
- Frontend: Node 20.19+ or 22.12+, npm ci; npm test; npm run lint; npm run build.
- Browser: install Playwright browsers using npx playwright install, start local preview and API with synthetic data, then run node scripts/browser-audit.mjs from frontend. Set RG_BROWSER_REPORT to a scratch output file.
- Soak: from repo root run Python with backend dependencies, python tools/soak.py --output path/to/scratch/soak.jsonl --seconds 7200. Successful completion must be true.
- Deployment: docker compose -f backend/docker-compose.yml config --quiet; execute migrations against disposable PostgreSQL with required extensions before accepting deployment.
