---
name: new-bounded-context
description: Créer un nouveau bounded context complet dans backend-api avec DDD, architecture hexagonale et TDD.
metadata:
  source: "backend-api/.claude/commands/new-bounded-context.md"
  migratedFrom: "claude"
  kind: "command"
---

# New Bounded Context

Codex port of Claude command `backend-api/.claude/commands/new-bounded-context.md`.

Invocation: `/new-bounded-context [arguments]`.

Codex adaptation rules:
- Treat `$ARGUMENTS`, `$1`, `$2`, etc. as the user's supplied arguments or request text.
- Treat Claude `@path` references as files to read from the current repo or workspace; if the exact relative path does not resolve, locate the nearest matching file before proceeding.
- Execute shell examples only when they are relevant to the user's current request and safe under the active Codex approval policy.
- Keep outputs, reports, and generated files in the paths requested below unless the user directs otherwise.

---

# /new-bounded-context — Scaffold a complete Bounded Context

You are creating a new Bounded Context for the JobAI platform from scratch.

**Arguments:** `$ARGUMENTS`
Expected format: `<context_name> "<description>"`
Example: `job_search "Manage job postings, applications and search agents"`

---

## Your task — full context bootstrap:

### STEP 1 — DDD Analysis
Define:
- **Aggregate Root**: main entity with identity
- **Entities**: other identifiable objects
- **Value Objects**: immutable, no identity (emails, scores, titles...)
- **Domain Services**: cross-entity rules
- **Domain Events** (optional): what this context emits
- **Relationships** with other Bounded Contexts

### STEP 2 — Directory structure to create
```
app/
├── domain/<context>/
│   ├── __init__.py
│   ├── entities.py
│   ├── value_objects.py
│   └── domain_services.py       # only if needed (YAGNI)
├── application/<context>/
│   ├── __init__.py
│   ├── ports.py                 # abstract interfaces
│   └── use_cases.py
├── infrastructure/
│   ├── persistence/
│   │   ├── models/<context>.py
│   │   └── repositories/<context>_sqlalchemy.py
└── presentation/api/v1/
    └── <context>_routes.py

tests/
├── domain/<context>/
│   └── test_<entity>.py
├── application/<context>/
│   └── test_<usecase>_use_case.py
├── infrastructure/<context>/
│   └── test_<context>_repository.py
├── presentation/
│   └── test_<context>_routes.py
└── fakes/
    └── in_memory_<context>_repo.py
```

### STEP 3 — Generate all files in order

**3a. Domain layer** (entities.py + value_objects.py)
- `@dataclass(slots=True)` for entities
- `@dataclass(frozen=True, slots=True)` for value objects
- Validation in `__post_init__`
- Zero external imports

**3b. Application layer** (ports.py + use_cases.py)
- Abstract port with all needed methods
- At least one use case (the main creation one)
- AppError subclasses for failure cases

**3c. Fake repository** (tests/fakes/)
- In-memory dict-based implementation of the port
- Used in all application-level tests

**3d. Infrastructure layer** (ORM model + repository)
- SQLAlchemy Mapped model
- `_to_domain()` and `_to_model()` private functions
- Async session via dependency injection

**3e. Presentation layer** (DTOs + route)
- Pydantic v2 request/response models
- FastAPI router with proper status codes
- Mapper function domain entity → response DTO

**3f. DI wiring** (app/core/dependency.py)
- Add factory function for the new use case

**3g. Alembic migration**
```bash
poetry run alembic revision --autogenerate -m "add_<context>_table"
poetry run alembic upgrade head
```

### STEP 4 — Register routes
In `app/main.py` or `app/presentation/api/v1/router.py`:
```python
from app.presentation.api.v1.<context>_routes import router as <context>_router
app.include_router(<context>_router, prefix="/api/v1", tags=["<Context>"])
```

### STEP 5 — Validation checklist
Run all checks:
```bash
poetry run pytest tests/domain/<context>/ tests/application/<context>/ tests/infrastructure/<context>/ -v
poetry run pytest tests/presentation/api/v1/ -v -k <context>
poetry run ruff check .
poetry run mypy .
```

Verify:
- [ ] domain/ has zero imports from infra/app/presentation
- [ ] application/ has zero imports from infra
- [ ] All ports are abstract (ABC or Protocol)
- [ ] All routes delegate to use cases
- [ ] Migration generated and applied
- [ ] All tests green
