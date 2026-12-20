# IOFT CRM — Day 1 Phase 5 Backend Foundation Patch

This patch is based on the uploaded source archive. It is a set of complete replacement files plus one new model and one Alembic migration.

## Changes

1. Adds `SchoolPartnershipAcademicYear` as a child record of a continuing school partnership.
2. Adds create/list endpoints for academic years under an existing school partnership.
3. Changes school partnership creation so a repeated school + partnership name reuses the existing partnership and adds a new academic-year record rather than creating another partnership.
4. Backfills one academic-year child record for every existing school partnership during migration; the legacy `school_partnerships.academic_year` column is retained for compatibility and is not dropped.
5. Adds optional explicit collaboration links to training programs: either a school partnership academic year or a college engagement. Service validation rejects both links together, checks the linked collaboration is valid/active, and derives/validates the institution relationship.
6. Adds aggregate `expected_student_count` and `actual_student_count` to batches, with non-negative database constraints and service validation that actual count cannot exceed capacity.
7. Adds a program progress endpoint based on persisted batch and session records: `GET /api/v1/training/programs/{program_id}/progress`.

## Files changed

- `backend/app/database/models.py`
- `backend/app/modules/collaborations/school_partnership.py`
- `backend/app/modules/collaborations/school_partnership_academic_year.py` (new)
- `backend/app/modules/collaborations/school_partnership_schemas.py`
- `backend/app/modules/collaborations/service.py`
- `backend/app/modules/collaborations/routes.py`
- `backend/app/modules/training/training_program.py`
- `backend/app/modules/training/program_schemas.py`
- `backend/app/modules/training/batch.py`
- `backend/app/modules/training/batch_schemas.py`
- `backend/app/modules/training/service.py`
- `backend/app/modules/training/routes.py`
- `backend/migrations/versions/9f4a2d7c1e60_phase5_collaboration_relationships.py` (new)

## Important rollout notes

- Existing training programs remain valid because new collaboration foreign keys are nullable during the compatibility rollout. The current frontend must be updated to submit the appropriate collaboration reference before strict enforcement is enabled.
- No migration has been run against the user's database.
- No test suite, lint, or production build has been run, per the user's instruction to perform all testing at the end of Day 1.
- The patch archive intentionally contains source files only; no `.env`, private uploads, database backups, or virtual environments.
