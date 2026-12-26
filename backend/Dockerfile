# Stage 1: builder
FROM python:3.12-slim AS builder

RUN (apt-get update || apt-get update --fix-missing) && apt-get install -y --no-install-recommends \
    git \
    curl \
    gcc \
    g++ \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build

COPY pyproject.toml README.md ./
# Install hatchling and project dependencies first using a dummy package structure
RUN mkdir -p app && touch app/__init__.py
RUN pip install --no-cache-dir hatchling
RUN pip install --prefix=/install .

# Copy full application code and install project without re-downloading dependencies
COPY app/ ./app/
RUN pip install --no-deps --prefix=/install .

# Stage 2: runtime
FROM python:3.12-slim

RUN (apt-get update || apt-get update --fix-missing) && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

ENV GIT_PYTHON_REFRESH=quiet

COPY --from=builder /install /usr/local

RUN useradd -m -U appuser
USER appuser

WORKDIR /app
COPY --chown=appuser:appuser app/ ./app/
COPY --chown=appuser:appuser migrations/ ./migrations/

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

