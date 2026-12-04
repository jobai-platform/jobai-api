# Audit backend MVP — JOB-152

Owner: Forge  
Status: Refreshed — pending QA/PO/BO acceptance
Last validated: 2026-12-04
Source of truth: `app/`, `tests/`, `migrations/`, `docs/`, `../UBIQUITOUS_LANGUAGE.md`, and Linear JOB-152.  
Scope: backend MVP feature coverage, security, API contracts, bugs, tests and quality gates. No production, Timescale Cloud or production migration changes were made.  
Related Linear ticket: JOB-152

## Executive summary

The repository contains implemented slices for Users/Auth, Job Search, an incomplete AI Analysis workstream, Billing and private CV/avatar storage. The original audit baseline was `426 passed, 131 deselected`; a previously reported snapshot recorded `462 passed, 153 deselected` for the standard suite and `134 passed, 17 failed, 2 skipped, 462 deselected` for integration tests. A fresh replay from the JOB-152 branch is now recorded below. The audit found three urgent authorization vulnerabilities and two high-priority payment/storage risks that must be addressed before MVP exposure:

1. `POST /api/v1/users` is publicly callable and accepts `role` and `is_active`, allowing unauthenticated admin-account creation.
2. SearchAgent update/delete/run endpoints discard the authenticated Candidate ID and the use cases authorize by agent UUID only, enabling cross-Candidate modification, deletion and execution.
3. Stripe checkout accepts arbitrary success/cancel URLs, allowing untrusted payment return destinations.
4. Upload endpoints buffer the complete request before enforcing the size limit; CV object keys use the client filename and CV MIME validation trusts the request header.
5. AI analysis endpoints accept caller-supplied `candidate_id` values without checking the authenticated Candidate, exposing cross-Candidate analysis and match data/actions.

Critical/High findings were converted into child tickets JOB-154, JOB-155, JOB-156, JOB-157 and JOB-159 under JOB-152. Follow-up validation work is tracked in JOB-163, JOB-164, JOB-165, JOB-167 and JOB-168. No production system was touched.

Notion was successfully consulted through the supplied Engineering export. It is an adopted technical summary, while the linked Git specifications remain the source of truth for implementation details. The Engineering pages confirm hexagonal/DDD boundaries, Ollama-only AI, internal MCP JWT scope, a 15-minute access-token target, a 10/hour/candidate AI rate limit, mandatory CI quality gates, and that JOB-32 is not complete: infrastructure/orchestration are described as implemented, while application/presentation work and structured observability remain pending. The current repository conflicts with or does not satisfy several of these statements: access tokens default to 60 minutes, the observed CI workflow runs tests but not Ruff/Black/mypy, FastAPI docs remain enabled, and AI route ownership is not enforced. No production system was touched.

## Method and commands

- Read `AGENTS.md`, `../UBIQUITOUS_LANGUAGE.md`, JOB-152 and the backend source/docs.
- Mapped routes, application use cases, domain entities, infrastructure adapters, migrations and tests.
- Reviewed the supplied Engineering export: Architecture, Security & Compliance, Bounded Contexts, Design Specs and Testing Strategy. Notion summaries were reconciled against repository code and Git docs; Git remains authoritative where the Notion page says so.
- Historical baseline: `poetry run pytest -q` → **426 passed, 131 deselected**.
- Previously reported standard validation snapshot (2026-12-03) → **462 passed, 153 deselected**; retained as historical/reporting context.
- Previously reported integration validation snapshot (2026-12-03) → **134 passed, 17 failed, 2 skipped, 462 deselected**; retained as historical/reporting context.
- Fresh standard replay from the JOB-152 branch (2026-12-03) → **450 passed, 146 deselected**.
- Fresh integration replay from the JOB-152 branch (2026-12-03) → **127 passed, 17 failed, 2 skipped, 450 deselected**.
- Fresh complete replay from the JOB-152 branch (2026-12-03) → **565 passed, 29 failed, 2 skipped**.
- Fresh `git diff --check` → **OK**.
- Fresh architecture import check → **no forbidden import violation detected**.
- Fresh Ruff validation → **416 errors**; no production correction was engaged.
- Fresh migration head check → **one head: `c9d2f7a1b4e8`**.
- Fresh targeted JOB-163/JOB-164-related tests → **3 passed, 2 deselected**.
- Provenance: the reported validation comment identifies `/Users/rsantos/Lab/jobai/backend-api` but states that the observed branch was `feature/job-163-application-implementer-les-use-cases`, not the JOB-152 branch. It is therefore evidence to qualify, not a fresh JOB-152 execution.
- Historical integration attempt: `poetry run pytest -m integration -q` was blocked by unavailable PostgreSQL at `localhost:5433`; the fixture failed while opening the async connection (`PermissionError: [Errno 1] Operation not permitted`). This remains historical context only.
- `poetry run alembic heads` → one head: `c9d2f7a1b4e8`.
- `poetry run ruff check .` → failed with **430 errors**, including invalid package name `backend-api`, import ordering, unused imports, undefined names in a fake, outdated typing and line-length violations.
- `poetry run black --check .` → failed; **128 files would be reformatted**.
- `poetry run mypy .` → failed before analysis because `backend-api` is not a valid Python package name.

### Fresh replay — 2026-12-04

The official repository was verified at `/Users/rsantos/Lab/jobai/backend-api`. The
working tree was checked out on `feature/job-162-atlas-implementer-le-parcours-profile`,
not the expected JOB-152 branch. The local branch
`feature/job-152-audit-backend-mvp-features-manquantes` exists and resolves to the same
commit (`91118b6e1f6e1af8c4e9dacc16034dc41f230641`), so the results below are valid for
the same local snapshot but the checkout mismatch remains an evidence caveat. Remote
branch verification was not available because DNS resolution for `github.com` failed.

- `poetry run pytest -q` → **450 passed, 146 deselected**, exit 0.
- `poetry run pytest -m integration -q` → **127 passed, 17 failed, 2 skipped, 450 deselected**, exit 1.
- `poetry run pytest -m "" -q` → **565 passed, 29 failed, 2 skipped**, exit 1.
- `poetry run ruff check .` → **416 errors**, exit 1.
- `poetry run alembic heads` → **one head: `c9d2f7a1b4e8`**, exit 0.
- Architecture/import scan → no forbidden framework imports in `domain` or infrastructure imports in `application`; direct infrastructure imports from presentation remain in `auth_routes.py` and `presentation/security/deps.py`.
- Layer tests → `tests/domain/`: **145 passed**; `tests/application/`: **164 passed**; `tests/infrastructure/`: **48 passed, 37 deselected**; `tests/presentation/`: **30 passed, 109 deselected**.
- `git diff --check` → **OK**, exit 0.
- No production change, commit, push, PR, merge or Linear transition was performed.

The 17 integration failures are reproducible and remain unqualified: six RefreshToken
repository tests and eleven registration/login/refresh/rate-limit tests. The complete
suite adds twelve presentation failures covering password reset, billing history and
Stripe billing routes. Two SQLAlchemy warnings report transactions already
deassociated from the connection. These failures remain closure blockers until fixed
or explicitly accepted by the required reviewers.

The passing test count is useful regression evidence but is not full coverage: the fresh integration replay contains 17 failures, while the fresh complete replay contains 29 failures. The previous reported snapshot differs from the fresh JOB-152 replay and must not be used as its substitute.

## Reported validation snapshot and closure gates — 2026-12-03

The following evidence was replayed from `/Users/rsantos/Lab/jobai/backend-api` on the JOB-152 branch on 2026-12-03:

| Check | Result | Closure implication |
|---|---|---|
| Standard pytest suite | `450 passed, 146 deselected` | Positive regression signal; not sufficient for full acceptance. |
| Integration suite | `127 passed, 17 failed, 2 skipped, 450 deselected` | Open gate; QA must qualify or explicitly arbitrate the 17 failures. |
| Complete suite | `565 passed, 29 failed, 2 skipped` | Open gate; 12 additional failures occur outside the integration marker. |
| `git diff --check` | OK | No whitespace/diff formatting issue detected. |
| Architecture import check | No forbidden import violation detected | Positive for the checked branch snapshot. |
| Ruff | 416 errors | Existing quality debt remains; no correction was included in this audit refresh. |
| Targeted JOB-163/JOB-164-related tests | `3 passed, 2 deselected` | Narrow positive signal only; does not accept the open dependencies. |
| Alembic heads | `c9d2f7a1b4e8` (one head) | Head topology is singular; DB upgrade/downgrade smoke tests remain required. |

## Linear traceability snapshot — 2026-12-03

The related Linear records were checked during this review. Their observed statuses are:

| Ticket | Scope | Observed status | Audit implication |
|---|---|---|---|
| JOB-154 / JOB-155 / JOB-156 / JOB-157 / JOB-159 | Critical/High security findings | Done | Delivery status is recorded; acceptance of JOB-152 is still gated by QA/PO/BO and replay evidence. |
| JOB-163 | JobPosting/Application use cases and authorized indexing | In Progress | Open dependency; not accepted for JOB-152. |
| JOB-164 | SEC-06 indexing and embedding integrity | Backlog | Open dependency; not resolved or risk-accepted. |
| JOB-165 | BusinessAccount ownership and AI indexing | Backlog | Follow-up remains open. |
| JOB-167 | JobPosting deletion/restoration and embedding invalidation | Backlog | Product decision and implementation follow-up remain open. |
| JOB-168 | Users/Auth, refresh-token and rate-limit regressions | Backlog | The 17 reported integration failures remain unaccepted. |

Current closure gates:

- [ ] JOB-163 accepted or explicitly risk-accepted by QA, PO and BO.
- [ ] JOB-164 / SEC-06 resolved or explicitly risk-accepted.
- [ ] JOB-165 remains the BusinessAccount ownership follow-up.
- [ ] JOB-167 records the product decision and implementation plan for JobPosting deletion/restoration.
- [ ] JOB-168 tracks the Users/Auth/refresh-token/rate-limit regressions observed in the fresh replay.
- [ ] QA has formally arbitrated the 17 integration failures.
- [ ] QA, PO and BO have explicitly accepted the audit report.

These gates are not satisfied by `No findings` reviews alone. JOB-152 must not be considered closed while any gate remains open.

## MVP capability matrix

| Capability | Status | Evidence | MVP impact / recommended ticket |
|---|---|---|---|
| Candidate registration and login | Partial | `app/presentation/api/v1/auth_routes.py`, auth application tests | Registration/login exist, but public `/users` creates a conflicting privileged path. Fix JOB-154. |
| Refresh/logout and token rotation | Present, verify in integration | auth routes, refresh-token domain/repository tests, migrations | Good unit/application coverage; DB and cookie behavior need integration execution. |
| Password reset | Present, verify operationally | `docs/api/password-reset.md`, auth routes/use cases | Email provider and production secret configuration need deployment verification. |
| LinkedIn OAuth | Partial | LinkedIn routes/use cases, redirect allowlist tests | Flow and CSRF state exist; product documentation/source comparison is missing. |
| Roles and soft-delete | Partial | user routes, `CandidateRole`, soft-delete tests | Role assignment is unsafe on public user creation; soft-deleted count/repository semantics need review. JOB-154. |
| JobPosting/search | Present, verify integration | job routes, scraper adapter, repository tests | Search route exists; rate/plan enforcement is not demonstrated by evidence. |
| SearchAgent | Partial / security blocker | CRUD/run routes and use cases | CRUD exists but ownership is not enforced on mutations. JOB-155. |
| Freemium/Pro/Enterprise rules | Partial | billing domain and subscription use cases | Plans and Freemium provisioning exist; explicit SearchAgent/application quotas need end-to-end tests. |
| AIAnalysis / MatchScore | Partial / JOB-32 incomplete | Notion Bounded Contexts and Design Specs; AI routes, LangGraph pipeline, Ollama adapters, vector migrations | Notion explicitly says application/presentation and observability work remain pending. The repository contains related artifacts, but JOB-32 cannot be accepted as complete; ownership and PII-sanitization gaps remain. |
| Embeddings/vector storage | Partial / environment-dependent | Timescale adapter and migration `aac3238ce036` | Fresh integration execution reached the database but the suite remains red; PostgreSQL/pgvector/Timescale migration smoke tests are still required. |
| Billing checkout/webhooks/history | Partial / security blocker | Stripe routes/gateway, billing docs/tests | Webhook signature verification exists; checkout return URLs are caller-controlled. JOB-156. |
| Billing profile/customer portal | Partial | billing profile routes/models/docs | Read models exist; complete portal endpoint and frontend contract are not evidenced in the backend route inventory. |
| CV/avatar storage | Partial / security blocker | storage ports, S3 adapter, upload use cases/routes | Private access and avatar signatures exist; CV signature, buffering and filename handling need hardening. JOB-157. |
| Frontend API contract | Partial | route/schema inventory and Postman auth collection | Auth contract is documented; no authoritative Notion contract was available for all bounded contexts. |

## Security register

| ID / severity | Finding and scenario | Evidence | Mitigation and required test |
|---|---|---|---|
| SEC-01 Critical | Public user creation accepts `role=admin` and `is_active`; an unauthenticated caller can create an admin Candidate. | `users_routes.py:181-215`; admin dependency is commented out at line 184. | JOB-154. Protect admin CRUD or remove it from the public surface; public registration must force Candidate/user and active defaults. Test unauthenticated/regular/admin cases. |
| SEC-02 Critical | SearchAgent mutations authorize only by UUID. A Candidate who obtains another agent UUID can update, delete or run it. | `search_agent_routes.py` receives `_current_user_id`; `search_agent_use_cases.py:82-165` never compares `agent.candidate_id`. | JOB-155. Pass authenticated Candidate identity into all commands and enforce ownership in application/repository queries. Test cross-Candidate update/delete/run. |
| SEC-03 High | Checkout success/cancel URLs are arbitrary user input and are sent to Stripe. | `schemas/billing.py:37-40`; `stripe_routes.py:151-162`. | JOB-156. Use configured frontend URLs or exact allowlist validation, including production HTTPS rules. Test external, localhost-in-production and path variants. |
| SEC-04 High | Upload body is fully read before size validation; CV keys include unsanitized client filename; CV type trusts `UploadFile.content_type`. | `users_routes.py:114-125`; `candidate_profile_routes.py` upload path; `cv_use_cases.py:40-55`. | JOB-157. Enforce request/multipart limits, stream or bounded-read, generate server-side keys, inspect signatures and test resource/name/content abuse. |
| SEC-05 Critical | AI analysis routes accept a caller-supplied `candidate_id` while ignoring the authenticated Candidate ID; a Candidate can compute/list/match against another Candidate's data by UUID. | `app/presentation/api/v1/ai_analysis_routes.py:39-109`; use cases operate on supplied IDs. | JOB-159. Derive Candidate identity from JWT and enforce ownership in use cases/repositories. Add cross-Candidate tests for compute, list, matches and indexing. |
| SEC-06 Medium | CORS allows all methods and headers while credentials are enabled. Origins are configured, but the attack surface is broader than needed. | `app/main.py:39-46`. | Restrict methods/headers to the frontend contract and add preflight regression tests. |
| SEC-07 Medium | Development secrets and MinIO defaults are present as defaults; production checks cover some of them but not all provider credentials. | `app/core/config.py:117`, `183-189`; `.env.example`. | Fail closed for production missing/placeholder secrets and document secret-manager requirements. Add config tests for every production secret. |
| SEC-08 Medium | Product rule requires Ollama-only inference, but configuration/domain objects still expose OpenAI provider/API-key settings and `.env.example` advertises an OpenAI fallback. | `app/core/config.py:194-206`; `app/domain/ai_analysis/value_objects.py`; `.env.example:66-73`. | Remove unsupported provider surface or explicitly reject non-Ollama settings at startup; add a test proving no cloud provider can be selected. |
| SEC-09 Medium | FastAPI Swagger/OpenAPI documentation is enabled by default, contrary to the production checklist requiring it to be disabled or protected. | `app/main.py:18-24`; Notion Security & Compliance production checklist. | Disable `docs_url`/`redoc_url` in production or protect them; add production configuration tests. |
| SEC-10 Medium | The documented Langfuse PII-sanitization middleware and self-hosted observability controls are not identifiable in the current code inventory; LLM fallback logging includes response content. | Notion Security & Compliance; `app/application/ai_analysis/use_cases.py:112-113`. | Implement and test PII redaction before tracing/logging; never log raw model output or candidate data. |

## Bug and quality register

| ID / severity | Evidence | Impact | Proposed correction |
|---|---|---|---|
| BUG-01 High | `REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN", "7"))` in `app/core/config.py:120`; documented variable is `REFRESH_TOKEN_EXPIRE_DAYS`. | Configuring the documented variable has no effect; refresh expiry silently remains 7 days. | Read `REFRESH_TOKEN_EXPIRE_DAYS` and add a settings regression test. |
| BUG-02 High | Notion Security & Compliance requires 15-minute access tokens; code defaults `ACCESS_TOKEN_EXPIRE_MINUTES` to 60. | Access-token exposure window is four times longer than the adopted target. | Set the production/default target to 15 minutes, make the value explicit per environment, and add config/JWT expiry tests. |
| BUG-03 High | `poetry run mypy .` stops on invalid package name `backend-api`; Ruff reports 430 errors; Black reports 128 files. Notion says every PR runs all four gates, but `.github/workflows/backend-ci.yml` currently runs only `pytest -q` before the image build. | Quality gates do not provide the documented reliable signal. | Configure tool targets to `app`, `tests`, `migrations`, fix baseline violations, and add Ruff/Black/mypy steps to CI. |
| BUG-04 Medium | Integration tests require PostgreSQL/pgvector and are deselected from the default run; local `-m integration` cannot connect to `localhost:5433`. | Migration/repository/API regressions can pass the default test command unnoticed. | Make CI run both non-integration and integration suites with a service; publish separate results. |
| BUG-05 Medium | Migrations have one linear head (`c9d2f7a1b4e8`), but migration smoke tests are DB-dependent and could not execute. | Schema/model drift remains unverified in this audit environment. | Run migration upgrade/downgrade smoke tests against the CI PostgreSQL image and verify extension availability. |

## Prioritized implementation backlog

1. **Critical — JOB-154:** remove public role escalation on user creation.
2. **Critical — JOB-155:** enforce Candidate ownership for SearchAgent mutations.
3. **High — JOB-156:** allowlist Stripe checkout return URLs.
4. **High — JOB-157:** harden CV/avatar upload limits, names and content validation.
5. **Critical — JOB-159:** enforce Candidate ownership on AI analysis endpoints.
6. **High — follow-up:** correct refresh-token configuration and align access-token expiry with the 15-minute policy.
7. **Medium — follow-up:** enforce Ollama-only configuration and remove OpenAI fallback surface.
8. **Medium — follow-up:** disable/protect Swagger, narrow CORS, implement PII sanitization and redact logs.
9. **Medium — follow-up:** repair Ruff/Black/mypy configuration and restore the documented CI quality gates.
10. **Medium — follow-up:** run integration tests in CI with PostgreSQL/pgvector and verify migrations.

## MVP recommendation

Do not expose the MVP to untrusted Candidates until JOB-154, JOB-155 and JOB-159 are fixed and their cross-account tests pass. Complete JOB-156 and JOB-157 before enabling billing and user file uploads. JOB-32 remains incomplete until its pending application, presentation, observability and security acceptance criteria are validated. The remaining quality-gate and configuration issues can be delivered immediately after these security blockers, but integration validation is required before accepting the backend as production-ready.

Required reviewers for handoff: **QA, PO and BO**. JOB-152 must remain out of `Done` until all three explicitly accept the report, the Critical/High child tickets are reviewed, the 17 integration failures are arbitrated, and the closure status is reconciled in Linear.
