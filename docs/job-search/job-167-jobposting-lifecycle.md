# JOB-167 — JobPosting lifecycle

- Owner: Forge
- Status: Implemented on `feature/job-167-jobposting-suppression-soft-delete`; pending QA/PO/BO review
- Source of truth: Linear JOB-167, PO decision recorded on 2026-12-07, `UBIQUITOUS_LANGUAGE.md`
- Scope: Backend JobPosting soft-delete, restoration, Application history visibility and embedding invalidation
- Related tickets: JOB-163, JOB-165

## Product decision

JobPosting uses reversible soft-delete through `deleted_at`. Public and unauthorized
reads of a deleted JobPosting return `404`; mutations, new Applications and
indexing return `409`. Existing Candidate Applications remain readable and expose
the deleted state of their JobPosting.

Restoration is restricted to the authorized BusinessAccount owner or an admin.
Restoration clears `deleted_at` but never reactivates embeddings automatically;
an explicit authorized indexing request is required.

## Embedding retention

Deletion invalidates the JobPosting embedding in the same database transaction
boundary as the lifecycle update. Invalidated embeddings are excluded from vector
search and may be retained for up to 365 days under the technical retention
policy before purge. Purging an embedding never removes the JobPosting or its
historical Applications.

## Auditability

Successful deletion and restoration emit structured audit log records containing
the action, JobPosting identifier, actor identifier and relevant timestamp.
