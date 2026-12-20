# Day 2 Patch Notes

## Changed files

- `backend/app/modules/training/service.py`
  - Require exactly one collaboration reference when creating a new training program.
  - Validate program start/end dates against the selected school academic year or college engagement where date boundaries are configured.
  - Enforce forward-only batch status transitions.
  - Enforce forward-only training session status transitions.
  - Scope program progress batch/session aggregates to the current trainer's assigned records.
  - Remove duplicate notification-service import.
- `backend/app/modules/training/training_program.py`
  - Remove duplicate relationship declarations; no schema change.
- `backend/tests/test_follow_up_reminders.py`
  - Add the missing SQLite `notification_preferences` table, unique constraint, and user index to the test schema.
- `backend/test_email.py` → `backend/email_smoke_check.py`
  - Rename the standalone smoke script so pytest does not collect it as a test module.
- `docs/DAY2_TECHNICAL_AUDIT.md`
  - Record reviewed implementation, addressed issues, remaining SRS gaps and verification status.

## Install

Extract this ZIP over a copy of the project, preserving your `.env` and local database. Review changed files before replacing local copies. Do not overwrite `.env` or any private uploads.

No Docker setup is used. No migration is included or required by these changes.


### Additional training workflow files
- `backend/app/modules/training/trainer_assignment.py` — trainer confirmation fields.
- `backend/app/modules/training/assignment_schemas.py` — confirmation response schemas.
- `backend/app/modules/training/routes.py` — trainer confirmation and attendance endpoints.
- `backend/app/modules/training/service.py` — trainer-owned confirmation, attendance permissions, attendance summaries.
- `backend/app/modules/training/attendance.py` and `attendance_schemas.py` — session attendance model and validation.
- `backend/app/database/models.py` — attendance model registration.
- `backend/migrations/versions/9c4f2a7b1d30_add_trainer_assignment_confirmation.py`
- `backend/migrations/versions/a17d5e8c4b20_add_training_session_attendance.py`

Apply migrations only during the planned final deployment/verification window after checking the current database revision and taking a backup.

## Follow-on: Regional Manager scope-management UI
- `frontend/src/pages/Users.tsx`: added a Regions action for Regional Manager accounts, scope listing, scope creation and confirmed removal.
- `docs/DAY2_GEOGRAPHIC_ACCESS_NOTES.md`: documented the UI behavior and remaining geographical access gaps.
- No database migration was required; this uses the existing `user_geographic_scopes` endpoints and migration `b26e9a4d7c31`.

### v5 geographical collaboration enforcement
- Added Regional Manager access to collaboration route role gates.
- Applied institution-backed geographic filtering to school partnership and college engagement lists and detail access.
- Enforced the same scope on collaboration edits, status changes, active-status changes, and school academic-year access.
- Validated geographical scope when creating collaborations or changing their institution.

## Regional Manager training read-scope increment
- Added fail-closed geographical filtering to Training Programs, Batches, and Sessions through their linked institution/program hierarchy.
- Added geographical filtering to trainer-assignment list/detail queries through the associated training program.
- Added `REGIONAL_MANAGER` to the training read-role allowlist; write permissions remain unchanged pending write-path validation.
- No database migration required.


## Follow-on: Regional Manager Trainer Availability Scope
- Added Regional Manager read access to trainer availability endpoints.
- Availability list queries are filtered through the associated trainer profile country/state/city and the user's assigned geographical scopes.
- Availability detail, create, update and delete service operations validate the associated trainer's geographical scope before proceeding. Regional Managers remain read-only at the route permission layer.
- Trainer profiles currently do not contain a district field. District-specific scopes therefore fail closed for trainer availability until trainer district data is modeled; no broader fallback is granted.
- No migration was added. Backend compilation and ZIP integrity are the only checks performed for this package; pytest, frontend build and live API/database verification remain outstanding.

## Regional dashboard and reporting scope follow-on
- Regional Manager dashboard role is now enabled in the dashboard service.
- Institution counts use the shared fail-closed geographic scope query.
- Lead counts and detailed institution/lead reports are restricted to institutions in assigned scopes.
- Collaboration summary exposes only counts derived from scoped institutions.
- Scope with no assigned geography returns no institution/lead records.
- Full report-category coverage and live API verification remain pending; see audit notes.
