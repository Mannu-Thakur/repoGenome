# RepoGenome Backend

RepoGenome is an AI-powered software architecture intelligence platform. It analyzes codebases to construct comprehensive knowledge graphs, abstract syntax trees, and deep semantic indices. By integrating these structures with advanced LLMs, it provides rich, contextual insights into complex software architectures.

The backend is built with Python 3.12, FastAPI, SQLAlchemy (Async), Neo4j for graph storage, Redis for caching and Celery for background processing.

## Quick Start

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```
2. Fill in the required secrets in `.env` (like passwords, API keys).
3. Start the infrastructure and services using Docker Compose:
   ```bash
   docker-compose up -d
   ```

## Architecture

```
+-----------+        +-----------------+        +-------------+
|  GitHub   +<------>+ FastAPI Backend +<------>+ LLM Service |
+-----------+        +--------+--------+        +-------------+
                              |
       +---------------+------+------+-----------------+
       |               |             |                 |
+------v------+ +------v-----+ +-----v------+ +--------v--------+
| PostgreSQL  | |   Neo4j    | |   Redis    | | Celery Workers  |
| (Relational | | (Knowledge | | (Cache &   | | (Indexing, AI,  |
|  & Vectors) | |   Graph)   | |  Queues)   | |  Webhooks)      |
+-------------+ +------------+ +------------+ +-----------------+
```

## Environment Setup

Ensure you have Python 3.12+ installed.
1. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
2. Install dependencies:
   ```bash
   pip install -e ".[dev]"
   ```

## API Overview

Key API endpoints available when the service is running (default `http://localhost:8000`):
- `GET /health/live`: Basic liveness check.
- `GET /health/ready`: Readiness check ensuring DBs are connected.
- `GET /docs`: Swagger UI for complete API documentation.

## Development Setup

We use `ruff` for linting/formatting and `mypy` for static typing. Run the following to ensure code quality:
```bash
ruff check .
ruff format .
mypy app/
```

## Running Tests

To run the test suite:
```bash
pytest
```
For coverage:
```bash
pytest --cov=app
```

## Contributing

1. Create a feature branch
2. Ensure all tests and linters pass
3. Submit a Pull Request
