---
name: new-usecase
description: Créer un use case backend avec DDD, architecture hexagonale et TDD-first.
metadata:
  source: "backend-api/.claude/commands/new-usecase.md"
  migratedFrom: "claude"
  kind: "command"
---

# New Usecase

Codex port of Claude command `backend-api/.claude/commands/new-usecase.md`.

Invocation: `/new-usecase [arguments]`.

Codex adaptation rules:
- Treat `$ARGUMENTS`, `$1`, `$2`, etc. as the user's supplied arguments or request text.
- Treat Claude `@path` references as files to read from the current repo or workspace; if the exact relative path does not resolve, locate the nearest matching file before proceeding.
- Execute shell examples only when they are relevant to the user's current request and safe under the active Codex approval policy.
- Keep outputs, reports, and generated files in the paths requested below unless the user directs otherwise.

---

# /new-usecase — Scaffold a new Use Case (TDD First)

Avant de commencer, lire `../../../../UBIQUITOUS_LANGUAGE.md` et vérifier les patterns existants dans le bounded context ciblé.

You are implementing a new use case for the JobAI platform following strict Hexagonal Architecture + DDD + TDD.

**Arguments:** `$ARGUMENTS`
Expected format: `<bounded_context> <UseCaseName> "<short description>"`
Example: `candidates CreateCandidate "Register a new candidate with email and full name"`

---

## Your task — follow this EXACT order, no shortcuts:

### STEP 1 — DDD Context
Identify and state:
- Bounded Context: which one is affected
- Domain entities and value objects involved
- Any domain rules or invariants to enforce

### STEP 2 — User Story
Write:
```
As a <actor>, I want <action> so that <goal>.
```
Acceptance criteria (checklist format):
- [ ] Happy path
- [ ] Edge cases
- [ ] Error cases

### STEP 3 — TDD: Write tests FIRST
Generate complete pytest test files in this order:

**`tests/domain/<context>/test_<entity>.py`**
- Pure unit tests, no mocks, no DB
- Test entity creation, value object validation, domain rules

**`tests/application/<context>/test_<use_case>_use_case.py`**
- Use `tests/fakes/in_memory_<context>_repo.py`
- Test happy path, ConflictError, NotFoundError, edge cases

**`tests/presentation/api/v1/test_<context>_routes.py`**
- Use `client` fixture
- Test 201/200, 422 validation, 409 conflict, 404 not found

### STEP 4 — Design (no code yet, just structure)
List the files to create:
- `app/domain/<context>/entities.py` — which fields
- `app/domain/<context>/value_objects.py` — which VOs
- `app/application/<context>/ports.py` — which abstract methods
- `app/application/<context>/use_cases.py` — which command/result
- `app/infrastructure/persistence/models/<context>.py` — ORM fields
- `app/infrastructure/persistence/repositories/<context>_sqlalchemy.py`
- `app/presentation/api/v1/<context>_routes.py` — endpoint + DTO

### STEP 5 — Implementation (layer by layer)
Implement in this strict order:
1. Domain entities + value objects
2. Application port + use case
3. Fake repository (for tests)
4. Infrastructure repository (SQLAlchemy)
5. Pydantic DTOs + mapper
6. FastAPI route
7. Wire DI in `app/core/dependency.py`
8. Alembic migration if new table

### STEP 6 — Quality check
Verify before finishing:
- [ ] No SQLAlchemy in domain/ or application/
- [ ] No business logic in routes
- [ ] Use case raises AppError subclasses only
- [ ] All tests pass: `poetry run pytest tests/<context>/ -v`
- [ ] No ruff/mypy errors: `poetry run ruff check . && poetry run mypy .`
