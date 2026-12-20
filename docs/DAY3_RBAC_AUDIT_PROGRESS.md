# Day 3 RBAC Audit – Initial Progress

## Scope
Seven roles required by the Day 3 execution brief:
ADMIN, MANAGEMENT, REGIONAL_MANAGER, INSTITUTIONAL_COORDINATOR, EMPLOYEE, TRAINER_COORDINATOR, TRAINER.

## Confirmed findings from source inspection

### Fixed in this patch
- Regional Manager was already allowed by the backend institutions and leads read/write role lists, and the sidebar exposed those pages, but the React route guards omitted the role. The route guards now match the backend for those pages.
- Regional Manager was already supported by the dashboard service and reports backend route/service, but the dashboard API route and frontend Reports route/sidebar omitted the role. Those access-list mismatches are corrected.

### Remaining gaps requiring implementation/a deeper permission decision
- Institutional Coordinator is present in the frontend role union and sidebar dashboard/document navigation, but is not included in the dashboard backend route/service supported-role set or reports service permission map. It must not be granted access to data reports until institution-level record scoping is confirmed and implemented.
- Institutional Coordinator is not in the backend institutions or leads route role lists in the inspected source. Its exact SRS-approved scope needs to be implemented consistently before adding UI access.
- Dashboard service has explicit branches for Admin, Management, Regional Manager, Employee, Trainer Coordinator, and Trainer. It has no Institutional Coordinator branch.
- Frontend route guards and sidebar entries are separate permission lists. They need to be reconciled module-by-module against backend endpoint dependencies, not treated as security controls.

## Security baseline observed
- Backend `require_roles()` performs authenticated role checks and returns 403 when the role is not allowed.
- Dashboard and reports use backend role dependencies.
- Regional Manager geographic filtering exists in the shared `apply_geographic_scope` utility and is applied in several service paths; each endpoint still requires record-level verification.

## Files modified
- `backend/app/modules/dashboard/routes.py`
- `frontend/src/App.tsx`
- `frontend/src/components/layout/Sidebar.tsx`

## Verification status
- Source-level changes applied.
- Automated tests and frontend build have NOT been run in this pass.
- No database migration was needed.

## Second-pass endpoint and global-search audit

### Global search defect fixed
- `EMPLOYEE` was allowed to search trainer records even though the trainer API's general read-role set does not include `EMPLOYEE`. Trainer results have been removed from the Employee search categories.
- `REGIONAL_MANAGER` had no global-search categories despite having approved read access to institutions, leads, collaborations, training programs and batches. Those categories are now enabled.
- Global-search institution, contact, school-partnership and college-engagement queries now pass through `apply_geographic_scope`. This prevents Regional Manager search results from exposing records outside the user's configured geographic scope. The same scope helper is a no-op for roles other than Regional Manager.
- Lead, program and batch search already delegates to their respective scoped services and remains unchanged.

### Additional role observations
- `INSTITUTIONAL_COORDINATOR` is accepted by the document service's role allowlist, but the record authorization helper currently has no explicit coordinator-to-institution relationship. Do not interpret the allowlist as proof that coordinator access is correctly scoped. The exact coordinator assignment model and SRS scope must be confirmed before granting broader module access.
- Document operations do enforce related-record access before upload/download/version/status operations. The record-level rules use assigned employee ownership for institution/lead-linked records, trainer ownership for Trainer records, and assignment relationships for trainer access to training records. Regional Manager document access is currently limited to records assigned directly to that user because the current document helper explicitly notes that it does not use geographic region assignments. This is stricter than the geographic access model and should be aligned in a later targeted change after validating all related modules.
- Global search is authenticated at the route and applies a role-to-category allowlist in the service. The service did not previously include Regional Manager or Institutional Coordinator categories.
- Audit-log routes are restricted to ADMIN and MANAGEMENT.
- User administration routes inspected in this pass are ADMIN-only.
- Trainer identity requests are writable by ADMIN, MANAGEMENT and TRAINER_COORDINATOR; trainer self-service identity actions are TRAINER-only.
- Trainer management read access is ADMIN, MANAGEMENT, EMPLOYEE and TRAINER_COORDINATOR; management writes are ADMIN, MANAGEMENT and TRAINER_COORDINATOR. Regional Manager receives availability reads only, not full trainer profile access.
- Training reads include all roles except INSTITUTIONAL_COORDINATOR; program/batch/session/assignment writes are ADMIN, MANAGEMENT and TRAINER_COORDINATOR, with separate trainer confirmation and attendance permissions.
- Collaboration reads include ADMIN, MANAGEMENT, EMPLOYEE, TRAINER_COORDINATOR and REGIONAL_MANAGER. Writes currently also include REGIONAL_MANAGER; service-level geographic checks protect institution-linked collaboration records.
- Follow-up route role lists do not include REGIONAL_MANAGER, even though the follow-up service contains geographic-scope handling. This is a route/service mismatch to resolve against the SRS and intended RM workflow before changing permissions.

## Files modified in this second pass
- `backend/app/modules/search/service.py`
- `docs/DAY3_RBAC_AUDIT_PROGRESS.md`

## Verification status (second pass)
- `search/service.py` passed Python syntax compilation (`py_compile`).
- No API integration tests, role-isolation tests, full backend tests, or frontend build have been run. These remain reserved for the final verification stage.
- No database migration was introduced.


## Third-pass follow-up RBAC correction

### Fixed
- Added `REGIONAL_MANAGER` to the follow-up API read allowlist so managers can list and retrieve follow-ups linked to institutions in their assigned geographic scope.
- Added `REGIONAL_MANAGER` to the follow-up API write allowlist. The existing service already validates geographic access when creating and updating follow-ups, and detail/list access is scoped through the institution's geographic assignment.
- Kept `INSTITUTIONAL_COORDINATOR` excluded because the inspected source still does not establish a coordinator-to-institution authorization relationship.

### Verification status
- Change is source-inspected only; automated role-isolation tests and API tests remain pending final verification.
- No database migration was required.

## Fourth-pass document-management RBAC correction

### Fixed
- Document access for `REGIONAL_MANAGER` now uses the shared `ensure_geographic_access` policy against the linked Institution record instead of requiring the Institution to be assigned directly to that manager.
- The same geographic rule now applies to institution-linked contacts, school partnerships, college engagements, training programs, batches and sessions through their existing institution relationship checks.
- Regional Manager lead-document access now resolves through the lead's linked `institution_id` and geographic scope. Leads without a linked institution fail closed because the Lead model does not carry its own geographic fields.
- Employee ownership checks, Trainer self-access, Trainer Coordinator restrictions and global Admin/Management access remain unchanged.

### Important limitation
- `INSTITUTIONAL_COORDINATOR` remains in the document role allowlist, but its record-level relationship still falls back to employee assignment semantics for institution-linked records. The source inspected here does not establish a dedicated coordinator-to-institution assignment model, so this patch does not broaden coordinator access.

### Verification status
- `backend/app/modules/documents/service.py` passed Python syntax compilation (`py_compile`).
- No database migration was introduced.
- Document authorization integration tests, role-isolation tests, full backend tests and frontend build remain pending final verification.


## Fifth-pass Institutional Coordinator document-access hardening

### Fixed
- Removed `INSTITUTIONAL_COORDINATOR` from the document service read/manage role allowlists.
- The current database model registry contains no coordinator-to-institution assignment model or relationship. The previous allowlist could therefore let a coordinator pass the role gate and then fall through to Employee-style `assigned_employee_id` checks, which is not an explicit coordinator authorization policy.
- Until a supported institution assignment relationship is defined and implemented, document endpoints now fail closed for Institutional Coordinators rather than granting access based on an unrelated employee assignment.
- No other role permissions were changed.

### Verification status
- `documents/service.py` passed Python syntax compilation (`py_compile`).
- This is a source-level authorization hardening only; document authorization integration tests and the full suite remain pending final verification.
- No database migration was introduced.

## Sixth-pass collaboration frontend/backend alignment

### Fixed
- The collaboration API read allowlist includes `EMPLOYEE` and `REGIONAL_MANAGER`, but the frontend route guard and sidebar previously exposed the module only to ADMIN, MANAGEMENT and TRAINER_COORDINATOR.
- Added `EMPLOYEE` and `REGIONAL_MANAGER` to the `/collaborations` route guard and sidebar visibility so frontend navigation matches the existing backend read policy.
- Existing service-level geographic checks continue to scope Regional Manager collaboration list, detail, create and update operations through the linked Institution. Academic-year reads/writes first resolve the parent partnership through the same scoped lookup.
- `INSTITUTIONAL_COORDINATOR` remains excluded; no coordinator-to-institution assignment relationship has been established in the inspected models.

### Verification status
- Reviewed the complete collaboration route and service files and the relevant frontend route/sidebar sections.
- No backend behavior or database schema was changed in this pass.
- Frontend build and automated authorization tests remain pending final verification.

## Progress v7 – Training route visibility alignment

- Aligned the Training Programs frontend route guard and sidebar roles with the existing backend `READ_ROLES`: ADMIN, MANAGEMENT, REGIONAL_MANAGER, EMPLOYEE, TRAINER_COORDINATOR, TRAINER.
- The backend training write role list remains unchanged (ADMIN, MANAGEMENT, TRAINER_COORDINATOR); read access does not grant create/update permissions.
- Confirmed trainer availability endpoints apply Regional Manager geographic filtering. District-only scopes intentionally fail closed because Trainer currently has no district field; do not broaden access until the data model supports it.
- Trainer directory remains unavailable to Regional Managers because the general trainer directory service is not geographically scoped. Availability-only access is retained with geographic checks.
- No database migration added. Full API tests and frontend build remain pending.

## Eighth-pass trainer assignment and attendance authorization audit

### Confirmed protections
- Assignment list and detail queries scope TRAINER users to assignments linked to their own Trainer profile; out-of-scope detail lookups return 404.
- Regional Manager assignment reads are scoped through geographically scoped training programs.
- Assignment creation, editing and status changes remain restricted to ADMIN, MANAGEMENT and TRAINER_COORDINATOR.
- Trainer confirmation is a dedicated TRAINER-only endpoint. The service verifies that the authenticated user's Trainer profile owns the assignment and that it is still ASSIGNED with PENDING confirmation.
- Attendance writes are restricted at the route to ADMIN, TRAINER_COORDINATOR and TRAINER. The service independently verifies that a Trainer is assigned to the session/batch/program; cancelled sessions reject attendance updates.
- Batch attendance summaries resolve the batch and sessions through the caller's training scope.

### Remaining permission decision / limitation
- `INSTITUTIONAL_COORDINATOR` remains excluded from training read/write endpoints. No explicit coordinator-to-institution assignment relationship was found in the inspected source; adding it without a valid record-level scope would be unsafe.
- `EMPLOYEE` and `REGIONAL_MANAGER` have training read access only. The route's `WRITE_ROLES` intentionally excludes them.
- No code or database changes were needed in this pass; this was a source-level endpoint/service audit.

### Verification status
- Inspected complete training assignment route handlers, assignment scoping/service functions, trainer self-service routes and attendance authorization helpers.
- No automated tests or frontend build were run; these remain part of final verification.

## v9 – consolidated role matrix and dashboard/report audit

- Added `DAY3_RBAC_PERMISSION_MATRIX.md` with the seven-role capability matrix, source-level gaps, and required runtime verification cases.
- Confirmed Dashboard and Reports currently enable six roles; Institutional Coordinator is intentionally not enabled because no institution-assignment scope is represented in the inspected implementation.
- Confirmed dashboard service has distinct branches for Admin, Management, Regional Manager, Employee, Trainer Coordinator and Trainer.
- Confirmed report service exposes role-specific report categories for those same six roles.
- Reaffirmed Regional Manager trainer directory edge case: Trainer supports country/state/city but not district, so district-constrained trainer queries fail closed through the shared geographic filter.
- No permission expansion or database migration was made in this pass; this avoids granting unsupported Institutional Coordinator access or broadening data visibility without tests.
- Verification remains source-level only; runtime authorization tests and frontend production build are pending.

## v10 – consolidated endpoint security review

- Reviewed audit, notifications, documents, institution contacts, trainer identity, profile-photo, training, collaboration, follow-up and user route groups.
- Confirmed document service performs role and linked-record checks for listing, upload, status, versions, expiry, download and preview; preserve these service-level checks.
- Identified a HIGH PRIORITY institution-contact authorization gap: service list/detail helpers resolve parent institution/contact IDs but do not enforce caller assignment/geographic scope. Do not release before adding a shared parent-institution authorization check to all contact operations.
- Recorded notification role omissions (Regional Manager and Institutional Coordinator); current service is per-user, but no role expansion was made without explicit policy confirmation.
- Added detailed remediation and runtime test cases in `DAY3_RBAC_ENDPOINT_SECURITY_REVIEW_v10.md`.
- No code or database changes were made in this pass. Runtime tests and frontend build remain pending.

## v11 – Institution Contact Parent-Scope Enforcement

- Added a shared route-level authorization check that loads the parent Institution and applies `ensure_geographic_access` before contact list, detail, create, update, archive, and restore operations.
- Added `REGIONAL_MANAGER` to the contact route role allowlist; Regional Manager requests are now limited by the institution's assigned geographic scope.
- Kept Institutional Coordinator excluded because the current schema still has no verified institution-assignment relationship.
- Contact IDs remain constrained by both `contact_id` and `institution_id` in the service lookup, preventing cross-parent contact substitution.
- Validation executed: Python syntax compilation for contact routes, contact service, and geographic access helper passed.
- Not yet executed: API authorization tests, database-backed cross-institution tests, complete backend test suite, and frontend production build.
- No database migration required.


## v12 – Notification role alignment and endpoint review

- Added Regional Manager to notification endpoint roles. Notification operations remain bound to the authenticated user's own ID in the service layer.
- Rechecked lead, collaboration, report and document record-scope enforcement at source level.
- Added `DAY3_RBAC_ENDPOINT_SECURITY_REVIEW_v12.md` with findings and remaining verification cases.
- No migration, runtime tests or frontend build performed.

## v13 – Institution contact authorization regression coverage

- Added a shared parent-institution authorization check in the contact route layer and invoked it for create/list/detail/update/archive/restore.
- Enforced Regional Manager geography and Employee `assigned_employee_id` ownership.
- Removed Trainer Coordinator from contact route access until an explicit institution scope relationship is defined.
- Added `backend/tests/test_institution_contact_rbac.py` with six focused cases.
- Tests have been authored but not run; full backend/frontend verification remains for the final stage.

## v14 — HTTP-Level Institution Contact RBAC Regression Tests

Added `backend/tests/test_institution_contact_http_rbac.py`, which drives all six institution-contact endpoints through FastAPI's TestClient and exercises actual route-level role dependencies plus parent-institution authorization. Cases cover Employee cross-assignment denial, Regional Manager cross-region denial, Regional Manager missing-scope fail-closed behavior, and Trainer Coordinator role denial. Added `backend/requirements-test.txt` to declare the HTTP test client dependency without changing production requirements. Tests are added but have not yet been executed; final verification remains pending. See `docs/DAY3_HTTP_RBAC_TEST_PLAN_v14.md`.

## v15 – HTTP regression coverage expansion

Added HTTP-level regression tests for notification recipient isolation and Admin-only User Management endpoints. Existing institution-contact HTTP tests remain included. See `docs/DAY3_HTTP_RBAC_TEST_COVERAGE_v15.md` for module-by-module coverage and pending verification. Tests have not yet been executed.

## v16 – Core module HTTP role-denial matrix

Added `backend/tests/test_module_http_rbac_matrix.py` to exercise actual FastAPI routers for Institutions, Leads, Collaborations, Training, Documents and Reports. The test checks that an unassigned Institutional Coordinator receives HTTP 403 at each read entry point. This is role-boundary coverage only; record-level geographic and assignment isolation still requires dedicated positive/negative tests. The new test has not yet been executed.

## v17 – Record-level RBAC regression coverage

Added database-backed tests for multi-scope Regional Manager institution visibility, out-of-scope direct record denial, fail-closed missing scopes, and Employee/Regional Manager document record authorization. See `DAY3_RECORD_LEVEL_RBAC_TEST_COVERAGE_v17.md`. Tests are added but not executed; module-wide endpoint coverage remains pending.

## v18 – Collaboration and Training record-scope regression coverage

Added database-backed service regression tests for Regional Manager collaboration and training-program list scoping, direct-ID denial, and missing-scope fail-closed behavior. See `DAY3_RECORD_LEVEL_RBAC_TEST_COVERAGE_v18.md`. Tests are added but not executed; Lead, College Engagement, full Training graph, and Document/Report endpoint coverage remain open.

## v20 – Lead ownership hardening and document/report review

Employee lead creation, update and reassignment paths were tightened to prevent institution relinking and cross-employee reassignment. Employee assignable-user lookup is self-only. Added three lead record-scope regression tests (not executed). Document export/download/version/preview paths and report query role filters were source-reviewed; remaining runtime regression coverage is documented in `DAY3_RBAC_SECURITY_HARDENING_v20.md`.

## v21 – Detailed report record-scope regression tests

Added database-backed report service tests for Regional Manager geographic filtering, missing-scope fail-closed behavior, Employee assigned-lead filtering, Employee denial from trainer reports, and Admin organization-wide lead visibility. See `DAY3_REPORT_SCOPE_REGRESSION_v21.md`. Tests are added but not executed; full verification remains pending.

## v21 – Document metadata export HTTP security

Added HTTP route tests for metadata export filter delegation, formula-injection neutralization, audit logging, private storage-key exclusion, and response security headers. These tests mock the document visibility service and therefore do not claim end-to-end document record authorization.

## v23 – execution-based verification attempt

See `DAY3_VERIFICATION_RESULTS_v23.md` for exact commands and outcomes. Python compilation passed. Backend test collection is blocked by missing `python-jose` and unavailable package-index connectivity. Frontend build is blocked by missing Vite/Node type definitions in an incomplete dependency installation. PostgreSQL migration checks and API smoke tests were not run. The release remains unsigned-off.
