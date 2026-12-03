# JOB-163 — Application orchestration

- Owner: Forge
- Status: Implementation complete; PO accepted temporary admin-only indexing; follow-up JOB-165 tracks BusinessAccount ownership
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

## JobPosting indexing contract

The HTTP indexing route is restricted to the existing `admin` role guard. The
application use case also depends on the `JobPostingIndexAuthorizer` port, so
direct use-case calls cannot bypass authorization. The current adapter checks
the persisted actor role, loads the persisted `JobPosting`, rejects unknown
IDs, and rejects a caller-supplied description that differs from the persisted
source. The embedding metadata records the JobPosting ID and source.

BusinessAccount ownership is not implemented in this repository: no
BusinessAccount entity, persistence model, or ownership port exists on the
branch base. The PO explicitly accepts the admin ingestion boundary as a
temporary policy for JOB-163. BusinessAccount-scoped indexing is tracked in
JOB-165 and must replace this policy after the ownership model and migration
are delivered.
