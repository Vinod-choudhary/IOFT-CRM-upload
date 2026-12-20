# Day 3 – Report Scope Regression Coverage (v21)

## What changed

Added `backend/tests/test_reports_record_scope_rbac.py` with database-backed tests against the real detailed-report service. The fixture creates two institutions in different states and leads assigned to different Employees.

Coverage:

1. Regional Manager lead reports include only leads whose linked institution falls within the manager's geographic scope.
2. A Regional Manager with no geographic scope receives an empty lead report (fail closed).
3. Employee lead reports include only leads assigned to the authenticated Employee.
4. Employees cannot open the Trainers report category (403).
5. Admin lead reports remain organization-wide.

## Existing test coverage retained

The package retains prior contact, notification, user-management, core-module role-denial, geographic service, collaboration, training, and lead authorization test modules.

## Important boundaries

- These tests exercise the actual report service with SQLite, not the production PostgreSQL deployment.
- Document download/version/export paths have been source-reviewed in earlier progress notes, but this package does not claim complete HTTP-level document integration coverage.
- Regional Manager trainer reports remain fail-closed where the Trainer schema does not provide the geographic fields expected by the shared scope helper. A future data-model decision is needed before granting geographic trainer-directory/report visibility.

## Verification status

Tests in this file are added but not executed as part of this packaging step. Full backend tests, PostgreSQL integration checks, frontend production build, and final smoke tests remain pending.
