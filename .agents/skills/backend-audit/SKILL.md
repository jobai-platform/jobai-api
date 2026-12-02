---
name: backend-audit
description: Audit backend-api DDD and hexagonal architecture boundaries, tests and layer violations.
metadata:
  source: "backend-api/.claude/commands/audit.md"
  migratedFrom: "claude"
  kind: "command"
---

# Audit

Codex port of Claude command `backend-api/.claude/commands/audit.md`.

Invocation: `/audit [arguments]`.

Codex adaptation rules:
- Treat `$ARGUMENTS`, `$1`, `$2`, etc. as the user's supplied arguments or request text.
- Treat Claude `@path` references as files to read from the current repo or workspace; if the exact relative path does not resolve, locate the nearest matching file before proceeding.
- Execute shell examples only when they are relevant to the user's current request and safe under the active Codex approval policy.
- Keep outputs, reports, and generated files in the paths requested below unless the user directs otherwise.

---

# /audit — Hexagonal Architecture Violation Detector

Scan the codebase for architecture violations and report them.

**Arguments:** `$ARGUMENTS` (optional: specific path or context to audit)

---

## Run this full audit:

### 1. Layer boundary violations

Search for forbidden imports:

```bash
# SQLAlchemy in domain layer (FORBIDDEN)
grep -rn "sqlalchemy\|SQLAlchemy\|Mapped\|mapped_column\|Column" app/domain/ && echo "❌ VIOLATION: SQLAlchemy in domain" || echo "✅ domain clean"

# Pydantic in domain layer (FORBIDDEN)
grep -rn "pydantic\|BaseModel\|Field" app/domain/ && echo "❌ VIOLATION: Pydantic in domain" || echo "✅ domain no pydantic"

# FastAPI in domain layer (FORBIDDEN)
grep -rn "fastapi\|APIRouter\|Depends\|HTTPException" app/domain/ && echo "❌ VIOLATION: FastAPI in domain" || echo "✅ domain no fastapi"

# Infrastructure imported in application (FORBIDDEN)
grep -rn "from app.infrastructure\|import app.infrastructure" app/application/ && echo "❌ VIOLATION: infra in application" || echo "✅ application clean"

# Business logic in routes (check for if/raise that aren't delegated)
grep -rn "if.*raise\|raise.*Error" app/presentation/ && echo "⚠️  REVIEW: logic in presentation" || echo "✅ presentation clean"
```

### 2. Domain model quality

Check each entity and value object:
- [ ] Entities use `@dataclass(slots=True)`
- [ ] Value Objects use `@dataclass(frozen=True, slots=True)`
- [ ] Value objects validate in `__post_init__`
- [ ] No raw `str` for emails, no raw `float` for scores — value objects used

### 3. Application layer quality

For each use case:
- [ ] Single responsibility (one use case = one class)
- [ ] Raises `AppError` subclasses (not `ValueError`, not `HTTPException`)
- [ ] All dependencies injected via constructor (no globals)
- [ ] No direct DB access — only via ports

### 4. Repository mapping

For each SQLAlchemy repository:
- [ ] Has `_to_domain()` function
- [ ] Has `_to_model()` function
- [ ] Never returns ORM models outside infrastructure
- [ ] Session injected, not imported globally

### 5. Test coverage by layer

```bash
poetry run pytest tests/domain/ -v --tb=short
poetry run pytest tests/application/ -v --tb=short
poetry run pytest tests/infrastructure/ -v --tb=short
poetry run pytest tests/presentation/ -v --tb=short
```

Check that each bounded context has tests in ALL 4 layers.

### 6. Report format

Produce a summary:

```
AUDIT REPORT — JobAI Hexagonal Architecture
============================================

✅ CLEAN
  - domain/users: no violations
  - application/auth: no violations

❌ VIOLATIONS
  - [FILE:LINE] description of violation
  - [FILE:LINE] description of violation

⚠️  WARNINGS (review needed)
  - [FILE:LINE] possible issue

📋 MISSING TESTS
  - tests/domain/job_search/ — not found
  - tests/application/billing/ — not found

NEXT ACTIONS
  1. Fix violation X (blocking)
  2. Add missing tests for Y
```
