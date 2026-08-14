# RepoGenome Architecture

## Overview
RepoGenome is an AI-powered software architecture intelligence platform.

## Subsystems
- **AI Subsystem**: Handles query planning, code/graph/git/vector retrieval, context building, and LLM reasoning.
- **Index Pipeline**: Parses source code and indexes into PostgreSQL, Neo4j, and pgvector.
- **Validation Engine**: Validates LLM claims against ground truth databases.

## Technology Stack
- **API**: FastAPI, Python 3.12
- **Database**: PostgreSQL (Relational + Vector), Neo4j (Graph), Redis (Cache/Broker)
- **Background Jobs**: Celery
