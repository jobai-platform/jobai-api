# JOB-163 — Application orchestration

- Owner: Forge
- Status: In Progress; E2E and migration evidence produced; deletion semantics and BO acceptance remain blocked
- Source of truth: Linear JOB-163, `UBIQUITOUS_LANGUAGE.md`, backend implementation
- Scope: Candidate `Application` lifecycle and authorized `JobPosting` embedding indexing
- Related ticket: JOB-163 (parent JOB-152)

## Application contract

`CreateApplicationUseCase` requires the authenticated Candidate to match the
command Candidate, verifies that the `JobPosting` exists, rejects a duplicate
Candidate/JobPosting pair, and persists a submitted `Application`.

`GetApplicationUseCase` and `ListCandidateApplicationsUseCase` enforce the same
Candidate ownership boundary before reading data. Persistence uses a unique
constraint on `(candidate_id, job_posting_id)` and cascading foreign keys to
Candidate and JobPosting.

## JobPosting deletion semantics — BLOCKED

The current repository does not define a deletion policy for `JobPosting`.
The domain entity, ORM model, repository, migrations, and HTTP/application
contracts contain no soft-delete flag, hard-delete use case, restore operation,
or deleted-posting read policy. The existing foreign keys use `ON DELETE
CASCADE`, but this only describes database referential behavior; it is not a
product decision for the lifecycle of a JobPosting, its Applications, or its
embeddings.

### Cross-source audit

- Linear JOB-163 requires rejection of non-existent/deleted JobPostings but
  does not define whether deletion is physical, inactive, or soft-delete.
- Linear JOB-165 defines the future BusinessAccount ownership boundary and is
  not a deletion decision for JOB-163.
- Notion `Bounded Contexts` defines JobPosting/Application entities and AI
  embedding ports but no JobPosting deletion rule. Notion `Security &
  Compliance` defines Candidate cascade deletion of embeddings and analyses;
  it does not define JobPosting deletion or restoration.
- Repository models/domain code contain no JobPosting deletion state or
  restore operation. Migrations implicitly define database cascades for
  Applications, `job_embeddings`, and `ai_analyses`, but those referential
  actions are not a product retention or API policy.

No source therefore resolves the required behavior: `BLOCKED — décision produit
requise`.

Required product decision: `BLOCKED — décision produit requise`. Until that
decision is recorded, JOB-163 does not invent deletion behavior or add a
partial implementation. The decision must cover reads, creation and reads of
related Applications, indexing, existing embeddings, and any restoration
behavior and HTTP/application errors.

### Proposition non validée pour PO/BO

Cette proposition est fournie uniquement pour faciliter l’arbitrage ; elle
n’est pas implémentée et ne constitue pas une décision acceptée :

- Option A — soft-delete avec `deleted_at` : lecture publique en `404`, aucune
  nouvelle Application, Applications existantes conservées selon une règle de
  rétention explicite, embeddings invalidés et réindexation seulement après
  restauration ; restauration explicite et auditée.
- Option B — hard-delete : suppression irréversible du JobPosting avec ses
  Applications et embeddings dépendants ; aucune restauration possible.
- Option C — état métier `inactive` : JobPosting non publiable/non indexable,
  mais conservé et éventuellement consultable selon le rôle ; restauration par
  changement d’état.

PO/BO doivent choisir une option et préciser les statuts attendus (`404`,
`409` ou autre), la visibilité des Applications historiques, la rétention des
embeddings et la restauration. Forge ne recommande ni n’implémente une option
avant cet arbitrage.

## Candidate A/B isolation evidence

The real presentation/integration test
`tests/presentation/api/v1/test_application_routes.py::test_application_isolation_between_candidates`
creates Candidate A and Candidate B in PostgreSQL, creates a JobPosting, and
uses the real FastAPI client and database fixtures. It proves that A creates
and reads its Application, while B receives `403` with
`candidate_access_forbidden` for both a guessed Application ID and a direct
candidate-list access using A's ID.

Command and result:

```text
DATABASE_URL_TEST=postgresql+asyncpg://postgres:postgres@127.0.0.1:5433/jobai_db \
pytest -m '' -q tests/presentation/api/v1/test_application_routes.py
4 passed in 0.82s
```

## PostgreSQL migration evidence

Evidence was executed against the isolated local database `jobai_qa_163` on
the PostgreSQL container, not against a mock or SQLite database.

- Before: no Alembic version in the isolated database.
- `alembic upgrade head`: succeeded through `7f3c9e2a1b44 (head)`.
- Schema verification: `public.applications` and `public.job_postings` exist;
  the Applications primary key, two lookup indexes, and the unique
  `candidate_id/job_posting_id` constraint exist.
- `alembic downgrade c9d2f7a1b4e8`: succeeded; `applications` was absent and
  the version was `c9d2f7a1b4e8`.
- A second `alembic upgrade head`: succeeded; `applications` was restored and
  four application indexes/constraints were present.

The migration under review is
`migrations/versions/2026_12_03_1400-7f3c9e2a1b44_create_applications_table.py`.

Ticket-scoped integration command and result:

```text
DATABASE_URL_TEST=postgresql+asyncpg://postgres:postgres@127.0.0.1:5433/jobai_qa_163 \
pytest -m integration -q tests/infrastructure/job_search/test_application_repository.py \
tests/presentation/api/v1/test_application_routes.py
6 passed in 0.86s
```

The complete integration suite was also executed: `134 passed, 17 failed,
2 skipped, 462 deselected`. The failures are inherited refresh-token and
authentication/rate-limit failures outside the JOB-163 Application scope; the
ticket-scoped repository and presentation integration tests remain green.

## Review and handoff status

- QA review: `No findings.`
- PO review: `No findings.`
- BO review: `No findings.` (review only; not formal acceptance)
- `git diff --check`: `OK`.
- Temporary `admin-only` indexing remains the accepted JOB-163 policy.
- `BusinessAccount` ownership is explicitly out of scope and remains tracked
  by JOB-165; no BusinessAccount model, repository, or port was added here.
- E2E Candidate A/B isolation: demonstrated by the test above.
- PostgreSQL upgrade/downgrade/re-upgrade: demonstrated above.
- JobPosting deletion: `BLOCKED — décision produit requise`.
- BO acceptance: `BLOCKED — acceptation BO absente`; no acceptance is simulated.

Residual risks are therefore limited to the unresolved product deletion
policy, missing BO acceptance, and the pre-existing authentication/refresh
token integration failures noted above. No BusinessAccount ownership behavior
is inferred from this evidence.

## QA reprise — analyse détaillée des 17 échecs hérités

Rejeu exact :

```text
DATABASE_URL_TEST=postgresql+asyncpg://postgres:postgres@127.0.0.1:5433/jobai_qa_163 \
pytest -m integration -q --tb=no
134 passed, 17 failed, 2 skipped, 462 deselected, 2 warnings
```

### Refresh-token repository — 6 échecs hérités

Tests concernés :

- `tests/infrastructure/persistence/test_refresh_token_repository.py::test_save_and_find_by_token_hash`
- `::test_revoke_marks_token_revoked`
- `::test_revoke_is_idempotent`
- `::test_cascade_delete_removes_tokens_when_user_deleted`
- `::test_expired_token_roundtrip_preserves_is_expired`
- `::test_save_duplicate_token_hash_raises_integrity_error`

Cause observée : `SQLAlchemyRefreshTokenRepository.save()` ajoute la ligne sans
flush/commit, tandis que la fixture `db_session` configure `autoflush=False`.
Les tests attendent une visibilité immédiate ou une contrainte d’intégrité au
second appel. Le scénario de cascade ajoute une violation de clé étrangère
dans le même chemin de fixture. Cette zone appartient à Users/Auth, pas à
JOB-163 ; aucune correction n’est introduite ici.

### Authentification — 4 échecs hérités

Tests concernés :

- `tests/presentation/api/v1/test_auth_routes.py::test_refresh_returns_200_with_new_cookie_and_access_token`
- `::test_login_returns_refresh_token_in_cookie_and_not_in_body`
- `::test_login_returns_401_with_invalid_credentials`
- `::test_login_accepts_form_urlencoded`

Causes observées : le refresh retourne `401` lorsque le refresh token seedé
n’est pas visible via le chemin repository ci-dessus ; les tests de login
nominal créent un utilisateur sans mot de passe alors qu’ils tentent de se
connecter avec `_VALID_PASSWORD`; le test d’identifiants invalides attend le
message `Invalid email or password` alors que l’API retourne
`Invalid credentials`. Ces contrats appartiennent à Users/Auth, pas à
JOB-163.

### Registration/rate-limit — 7 échecs hérités

Tests concernés :

- `::test_register_with_username_persists_and_returns_it_from_users_me`
- `::test_register_without_username_returns_null`
- `::test_register_returns_409_on_duplicate_username`
- `::test_register_response_body_does_not_contain_refresh_token`
- `::test_register_returns_409_on_duplicate_email`
- `::test_register_refresh_cookie_is_usable_for_subsequent_refresh`
- `::test_register_assigns_freemium_subscription`

Cause observée : le limiter global `5/minute` est partagé par les appels
successifs depuis la même adresse de test ; les appels dépassant ce seuil
retournent `429` avant d’atteindre le scénario testé. Cette configuration de
test et cette politique de rate-limit appartiennent à Users/Auth, pas à
JOB-163.

### Arbitrage requis

Ces 17 échecs ne sont pas exclus comme « validés » par Forge : ils sont
reproduits, identifiés et restent ouverts jusqu’à validation explicite de QA,
PO ou BO. La correction doit être portée par le ticket Auth/Users approprié,
ou faire l’objet d’une décision QA/PO/BO documentée. Aucun changement JOB-163
n’est justifié par ces échecs.

## Demande d’acceptation BO

BO est invité à accepter explicitement le périmètre réellement livré :

- lifecycle Candidate/Application et isolation Candidate A/B ;
- indexation temporairement `admin-only` ;
- ownership `BusinessAccount` hors scope et suivie dans JOB-165 ;
- migration Applications PostgreSQL réversible ;
- aucun comportement de suppression/restauration `JobPosting` livré, car
  `BLOCKED — décision produit requise`.

L’acceptation BO doit confirmer séparément que cette absence de sémantique de
suppression est acceptable pour maintenir le ticket en attente. À ce jour,
`BLOCKED — acceptation BO absente` : aucune acceptation n’est simulée.

Therefore JOB-163 remains `In Progress` and must not be moved to `In Review`
or `Done` until the two explicit blockers are resolved.

## Revue QA/PO/BO — état courant

The current Linear status is `In Progress` and the decision remains `No-Go for
In Review / Done`. The three read-only reviews found no regression in the
diff; this does not constitute BO acceptance and does not arbitrate the 17
inherited authentication failures.

Next action: solicit the PO/BO deletion decision, obtain explicit BO
acceptance, obtain QA/PO/BO arbitration of the 17 inherited failures, then
re-run the complete suite and record the actual accepted result. No status
transition is proposed before those gates are resolved.

## JobPosting indexing contract

The HTTP indexing route is restricted to the existing `admin` role guard. The
application use case also depends on the `JobPostingIndexAuthorizer` port, so
direct use-case calls cannot bypass authorization. The current adapter checks
the persisted actor role, loads the persisted `JobPosting`, rejects unknown
IDs, and rejects a caller-supplied description that differs from the persisted
source. The embedding metadata records the JobPosting ID and source.

BusinessAccount ownership was intentionally deferred from JOB-163 and is
implemented by JOB-165. The indexing route now delegates authorization to the
application port backed by the persisted BusinessAccount owner; an admin who
does not own the BusinessAccount is rejected. The legacy admin-only policy is
therefore superseded for BusinessAccount-linked JobPostings.

### JOB-165 follow-up handoff

- Owner: Forge
- Status: Implemented on `feature/job-165-businessaccount-ownership-des-jobpostings-et`
- Source of truth: Linear JOB-165, backend implementation, and migration
- Scope: BusinessAccount entity/model/repository, JobPosting ownership field,
  owner-based AI indexing authorization, and not-found ordering
- Validation: ticket-scoped tests and migration metadata smoke test pass; the
  full suite retains pre-existing JOB-168 authentication/rate-limit failures
- Residual decision: legacy scraped JobPostings currently keep a nullable
  ownership field because no approved product rule assigns historical
  Candidate-search rows to a BusinessAccount. JOB-167 owns deleted-row
  lifecycle semantics.
