# JOB-164 — SEC-06 indexing and embedding integrity

- Owner: Forge
- Status: Implemented; validation complete; awaiting QA/PO/BO review
- Source of truth: Linear JOB-164, backend implementation and migration
- Scope: BusinessAccount-authorized JobPosting indexing and pgvector integrity
- Related ticket: JOB-164 (parent JOB-152; related JOB-163 and JOB-165)

## Security contract

`BusinessAccountJobPostingIndexAuthorizer` rejects missing, inactive, deleted,
cross-account, and non-owner actors before indexing. The application verifies
that the submitted description matches the persisted `JobPosting` and refuses
unknown JobPostings without invoking authorization.

Every indexed embedding stores the persisted BusinessAccount ID and a SHA-256
fingerprint of the normalized description. Re-indexing an unchanged posting is
idempotent; the unique `job_posting_id` constraint and PostgreSQL upsert handle
concurrent writes. Legacy rows remain nullable until an approved backfill rule
exists.

Embedding-provider and vector-store transport timeouts map to
`503 Service Unavailable` with stable application error codes. No provider or
database exception is exposed through the API.

## Evidence

- Targeted security/indexing tests: `14 passed, 4 deselected`.
- Full standard suite: `473 passed, 157 deselected`.
- Migration `b1c2d3e4f5a6` adds nullable owner and description-fingerprint
  columns to `job_embeddings`, with reversible upgrade/downgrade operations.
- Full Ruff/Black/mypy checks remain noisy because of pre-existing repository
  violations; no new targeted test failure or `git diff --check` failure was
  observed.
