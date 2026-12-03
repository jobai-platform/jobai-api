---
name: jobai-backend
description: "Utiliser pour tout travail dans backend-api : FastAPI, Python 3.13, DDD, architecture hexagonale, TDD et Ollama local."
---

# JobAI Backend

## Core Workflow

- Start from the ticket or spec. If neither exists, state the assumed scope before implementation.
- Follow TDD first for domain and application work: write or update the failing test before implementation.
- Run the smallest relevant test first, then broaden verification when shared behavior changes.
- Keep changes scoped to the current ticket. Do not introduce unrelated refactors.
- Prefer existing project patterns over new abstractions.

## Commands

```bash
poetry install
docker compose -f docker-compose.dev.yml up -d
poetry run alembic upgrade head
poetry run uvicorn app.main:app --reload
poetry run pytest -q
poetry run ruff check .
poetry run black .
poetry run mypy .
```

Layer-specific tests:

```bash
poetry run pytest tests/domain/ -q
poetry run pytest tests/application/ -q
poetry run pytest tests/infrastructure/ -q
poetry run pytest tests/presentation/ -q
```

## Architecture Rules

The backend uses hexagonal architecture with DDD.

- `app/domain/`: pure business logic. Stdlib only. No FastAPI, Pydantic, SQLAlchemy, or infrastructure imports.
- `app/application/`: use cases and ports. May import `domain/`. Must not import FastAPI, SQLAlchemy, or infrastructure.
- `app/infrastructure/`: concrete adapters. May import `domain/`, `application/`, SQLAlchemy, Stripe, Ollama clients, etc. Must not import `presentation/`.
- `app/presentation/`: FastAPI routes, Pydantic DTOs, and mappers. May import `application/`. Must not import infrastructure directly.

Never put business logic in routes. Use cases raise application errors, not HTTP exceptions. HTTP mapping belongs in presentation exception handlers.

## DDD Language

Use the shared terms from `../../../../UBIQUITOUS_LANGUAGE.md`: `Candidate`, `JobPosting`, `Application`, `SearchAgent`, `BusinessAccount`, `SkillMatch`, `AIAnalysis`, `Review`, `Rating`, and `Subscription`.

## Implementation Patterns

- Domain entities use `@dataclass(slots=True)`.
- Value objects use `@dataclass(frozen=True, slots=True)`.
- Domain raises custom domain exceptions or `ValueError` only for pure value validation; application use cases raise `AppError` subclasses.
- Application ports live in `app/application/<context>/ports.py`.
- One use case should have one focused responsibility.
- Infrastructure repositories implement application ports and map ORM models to domain entities.
- Dependency wiring belongs in `app/core/dependency.py`.

## Test Rules

Test in layer order:

1. `tests/domain/`: pure unit tests, no framework mocks.
2. `tests/application/`: use cases with fakes from `tests/fakes/`.
3. `tests/infrastructure/`: integration tests with DB rollback.
4. `tests/presentation/`: route tests with `AsyncClient` and dependency overrides.

Use `pytest-asyncio` with strict async behavior. Prefer fakes over mocks for domain and application tests.

## Ollama

Local AI inference uses Ollama only. Do not add OpenAI or Anthropic backend calls.

- `OLLAMA_BASE_URL`: local default `http://localhost:11434`, Docker value `http://ollama:11434`.
- `OLLAMA_LLM_MODEL`: default `mistral:7b`.
- `OLLAMA_EMBEDDING_MODEL`: default `nomic-embed-text`.
- Pull models with `./scripts/ollama-pull-models.sh` after starting Docker services.

## Database environments

- Local Docker: TimescaleDB service `db`, reachable from containers at `db:5432` and from the host at `localhost:5433`.
- Staging/production: use the environment's Neon PostgreSQL URL; never point local commands at Neon accidentally.
- `pgAdmin` is only a client: from the Docker network connect to `db:5432`.
- Keep migrations compatible with PostgreSQL plus `pgvector`; do not rely on Timescale-only behavior unless every target environment supports it.

## Quality Bar

- Python 3.13 minimum.
- Type hints required.
- Line length is 120 characters.
- Ruff uses broad rule coverage except docstring and `ANN101`/`ANN102` exclusions.
- Keep solutions KISS, DRY, SOLID, and YAGNI.
