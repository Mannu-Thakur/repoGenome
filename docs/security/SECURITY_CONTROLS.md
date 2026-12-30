# Defensive controls and trust boundaries

This document concerns implementation controls and local verification. It is not a formal security assessment or certification.

| Boundary | Implemented controls | Remaining verification |
|---|---|---|
| Browser to API | Auth, project access, CORS, request size, throttle, request identifier | Production deployment and origin validation |
| User to organization | Membership and role checks; unscoped local demo only | Live multi-tenant regression |
| Remote source to workspace | HTTPS validation, no redirects/submodules, Git config isolation, timeouts | Network egress and operating-system resource quotas |
| Archive to filesystem | Constrained portable paths, preflight, compression/size limits | Infrastructure disk quotas and cleanup on termination |
| Analysis to storage | Staged version and job status, source budget, parser error handling | PostgreSQL/Neo4j transactional and rollback testing |
| Scoped evidence to AI | Retrieval scope and bounded context, fallback mode | Provider budgets, privacy and controlled evaluation |
| CI to delivery | Read-only GitHub token permissions, audit and coverage reports | Branch protection, credential isolation, provenance |

STRIDE coverage is organized by control objective: authentication for spoofing, input validation and version integrity for tampering, request IDs and audit logs for repudiation, scope and redaction for disclosure, quotas and timeouts for denial of service, membership checks for privilege elevation. System-wide validation remains pending.
