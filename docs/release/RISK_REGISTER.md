# Outstanding release risks

| ID | Priority | Risk | Closure evidence |
|---|---|---|---|
| R01 | P0 | Database migration and rollback unverified | Live PostgreSQL upgrade, restore and read/write tests |
| R02 | P0 | Worker isolation and network egress need validation | Isolated staging worker with enforced limits |
| R03 | P0 | Python dependency inventory incomplete | Completed audit and remediation |
| R04 | P0 | Tenant controls need production-config test | Repeat all project/session tests using real services |
| R05 | P1 | Coverage and lint below target | Improve coverage and resolve actual diagnostics |
| R06 | P1 | Soak and load capacity incomplete | Successful two-hour soak and capacity evidence |
| R07 | P1 | Accessibility and visual regression incomplete | Automated and manual checks and baselines |
| R08 | P1 | AI budgets and behavior need provider evaluation | Ground-truth dataset and measured usage |
| R09 | P1 | Backup and recovery unexercised | Restore, rollback, and measured recovery times |
