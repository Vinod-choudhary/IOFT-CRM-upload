# IOFT CRM — Day 2 Technical Audit

**Baseline reviewed:** `IOFT-CRM-Full-Project.zip` supplied on 17 December 2026, together with the IOFT CRM SRS v1.0 (305 pages).

**Scope reviewed:** FastAPI entry point and router registration; SQLAlchemy model registry; collaboration and training models, schemas, services and routers; corresponding React pages and API calls; Alembic migration inventory; existing backend tests.

## Executive result

The baseline already contains substantial Phase 5 implementation: school partnerships and academic-year records, college engagements, training programs, batches, sessions, trainer assignments, trainer availability/conflict checks, notifications, and program progress aggregation. The React pages call matching collaboration/training endpoints. The source therefore does not need a new module or a replacement architecture.

Three correctness/security gaps were addressed in this package:

1. New training programs are now required to reference exactly one school partnership academic year or one college engagement.
2. Program dates are checked against the selected collaboration's date window when that window is defined.
3. Batch and session status changes now follow explicit forward-only transition maps; terminal states cannot be reopened.
4. Program progress aggregation now uses the same trainer-level batch/session scope as the corresponding read APIs, avoiding cross-batch aggregate leakage to trainer accounts.

A duplicate SQLAlchemy relationship declaration and duplicate notification-service import were also removed without changing the schema.

## Verified implementation inventory

| Area | Observed implementation | Status from static review |
|---|---|---|
| School partnerships | Create/list/read/update, status and active-status operations; continuing partnership can receive new academic-year records | Implemented; needs end-to-end verification |
| Academic years | Dedicated model, unique `(school_partnership_id, academic_year)` constraint, create/list endpoints | Implemented; no dedicated edit/archive endpoint observed |
| College engagements | Create/list/read/update, status and active-status operations; separate engagement records | Implemented; needs end-to-end verification |
| Training programs | CRUD/status, institution and collaboration references, progress endpoint | Implemented; new-record collaboration enforcement added |
| Batches | CRUD/status, aggregate expected/actual student counts, program relationship | Implemented; forward-only status transitions added |
| Sessions | CRUD/status, batch relationship, date/time/duration validation, overlap checks, schedule notifications | Implemented; forward-only status transitions added |
| Trainer assignments | CRUD/status, trainer/program/batch/session references, availability and conflict checks, reassignment notifications | Partially implemented against SRS; assignment role and multiple trainers are not modeled as rich assignment roles |
| Progress | Counts sessions and batches from database records | Implemented; trainer scoping corrected |
| Frontend integration | `Collaborations.tsx`, `TrainingPrograms.tsx`, and `Assignments.tsx` call matching API paths | Static path match observed; runtime behavior not verified |
| Authentication | Existing `require_roles` dependency used by collaboration/training routers | Implemented at route level; role matrix needs review |
| Model registration | Collaboration/training models imported through `app.database.models`; routers registered in `app.main` | Static registration observed |
| Migrations | Existing revisions include collaboration relationships and later institution/document/notification changes | Present; live database state not inspected |

## Important SRS gaps / risks still open

1. **Regional Manager access:** collaboration and training route role tuples do not include `REGIONAL_MANAGER`. Adding that role without record-level regional filtering would be unsafe. Implement a shared region-scope policy before granting access.
2. **Management write access:** current write-role tuples include `MANAGEMENT` for collaboration and training. SRS describes management as primarily read-oriented with configurable extra permissions. Replace broad role tuples with permission-based checks or confirm the approved access policy.
3. **Employee collaboration writes:** Employees are currently read-only on the collaboration routes. Confirm the operational permission matrix before expanding write access.
4. **Assignment acceptance/rejection:** trainers can read their scoped assignments, but assignment mutation routes are restricted to administrative/coordinator roles. SRS says acceptance/rejection may be enabled; no trainer response workflow was confirmed.
5. **Multiple trainers and assignment roles:** SRS describes lead/co-trainer/assistant roles and multiple trainers per program/batch. The current assignment record supports individual trainer rows, but does not expose a validated role field in the inspected model/schema.
6. **Attendance and session-wise participation:** no attendance model or attendance endpoints were observed in the reviewed training module. Aggregate student counts are present; attendance remains open.
7. **Training categories/topics and program detail fields:** the current program model is leaner than the SRS field list (e.g. mode, level, expected duration, department, coordinator and topic/module catalog). Confirm MVP scope before expanding the schema.
8. **Audit history for status changes:** state transitions are validated, but a dedicated history table/event record for each program/batch/session/assignment transition was not confirmed in this module.
9. **Geographical record scoping:** regional restrictions are an SRS requirement and cannot be considered complete from role checks alone.
10. **Integration runtime:** static frontend endpoint matching is not a substitute for browser/API end-to-end tests.

## Database and migration notes

- The baseline migration inventory includes `9f4a2d7c1e60_phase5_collaboration_relationships.py` and later revisions through `e8b4c2d691a0_add_crm_document_expiry_date.py`, plus `f16f2122501c_expand_institution_management.py`.
- Static inspection found 20 migration revisions connected to one head, `e8b4c2d691a0`; this is a source-file graph check, not a live database revision check.
- The inspected model definitions include FKs from programs to school academic years and college engagements; batches to programs; sessions to batches; assignments to trainers, programs, batches, and sessions.
- This package's code corrections do **not** change model columns or database constraints. No new Alembic revision is required for these changes.
- The live PostgreSQL database and current Alembic revision were not queried from this environment. Do not run migrations solely because this package was installed.

## Test and verification status

- Python syntax compilation was run for the two modified training model/service files and passed.
- The follow-up reminder test fixture was updated to create the `notification_preferences` SQLite table and index that the service now queries.
- The ad-hoc root-level `test_email.py` was renamed to `email_smoke_check.py` so pytest does not collect a non-test smoke script that imports a missing symbol.
- The backend pytest suite, frontend TypeScript build, live API calls, PostgreSQL migrations, and browser workflows were **not executed** as part of this package. No test-pass claim is made.

## Day 2 closure criteria

Before marking Day 2 complete, run the backend tests and frontend build in the actual developer environment; apply migrations only after confirming the database's current revision; then manually verify the collaboration → program → batch → session → trainer assignment workflows with at least one school and one college record. Verify all seven roles, especially regional data isolation, before internal MVP release.


## Day 2 follow-on implementation — trainer confirmation and attendance

The training module now includes two additional backend workflows:

- Trainer assignment confirmation is separate from operational assignment status. New assignments default to `PENDING`; the assigned trainer can accept or reject once. The response timestamp and remarks are retained. Reassignment resets confirmation to `PENDING`. The trainer response endpoint is restricted to the authenticated trainer's own assignment.
- Session attendance is stored once per training session with enrolled, present, and absent counts. Validation requires present plus absent to equal enrolled. Trainers can record attendance only for sessions covered by their own active assignments; Admin and Trainer Coordinator can record it operationally. A batch summary endpoint aggregates session records.

Two Alembic revisions were added after `e8b4c2d691a0`: `9c4f2a7b1d30` (assignment confirmation) and `a17d5e8c4b20` (session attendance). These revisions have not been applied to the user's PostgreSQL database.

Static compilation was performed after these edits. Runtime API/database tests remain intentionally deferred to the final verification stage.

## Follow-on: Regional Manager training read scope

Regional Manager access has been extended to the Training Management read APIs. Program queries are filtered through their linked institution's assigned geographical scopes; batch and session queries inherit the parent program scope; trainer-assignment lists/details inherit the scoped program IDs. The role is included in the training read-role allowlist. This is server-side query filtering and applies to direct API requests as well as UI requests.

Limitations: this increment is read-scope only. Regional Manager create/update/status operations for training entities remain unavailable through the existing training write-role allowlist; trainer availability, dashboards, and reports are not yet geographically scoped. Programs without a resolvable institution association are excluded from Regional Manager results (fail-closed). No schema migration was introduced.


## Follow-on: Regional Manager Trainer Availability Scope
- Added Regional Manager read access to trainer availability endpoints.
- Availability list queries are filtered through the associated trainer profile country/state/city and the user's assigned geographical scopes.
- Availability detail, create, update and delete service operations validate the associated trainer's geographical scope before proceeding. Regional Managers remain read-only at the route permission layer.
- Trainer profiles currently do not contain a district field. District-specific scopes therefore fail closed for trainer availability until trainer district data is modeled; no broader fallback is granted.
- No migration was added. Backend compilation and ZIP integrity are the only checks performed for this package; pytest, frontend build and live API/database verification remain outstanding.

## Dashboard/report geographical follow-on
Regional Manager dashboard visibility and core institution/lead statistics were added using `apply_geographic_scope`. Detailed institution and lead report queries now apply the same scope. The collaboration summary counts only partnerships/engagements linked to scoped institutions. Training, trainer, follow-up, export, and all remaining report-category scoping still require a complete review and automated verification; this is not a claim of full SRS completion.
