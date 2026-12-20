# Day 3 RBAC – Record-Level Service Coverage (v18)

## Scope added

Added `backend/tests/test_module_record_scope_services.py` to exercise the existing service functions used by CRM list and detail endpoints.

The new regression cases cover:

- Collaboration list filtering for a Regional Manager with one assigned state.
- Collaboration direct-ID lookup returning 404 for an institution outside that state.
- Training-program list filtering for the same Regional Manager.
- Training-program direct-ID lookup returning 404 for an out-of-scope institution.
- Training-program queries returning no rows when the Regional Manager has no geographic scope.

The tests use an in-memory SQLite database and real SQLAlchemy model/service queries. They do not mock the geographic-scope helper.

## Security coverage already present

- Institution contacts: HTTP denial cases for Employee, Regional Manager, missing Regional Manager scope, and Trainer Coordinator.
- Notifications: recipient-level HTTP authorization tests.
- User management: role-denial HTTP tests.
- Core module role-denial matrix: Institutions, Leads, Collaborations, Training, Documents, Reports.
- Document record authorization: Employee assignment and Regional Manager geography unit tests.
- Shared geographic helper: multi-scope, out-of-scope direct record, and fail-closed tests.

## Explicit gaps

- Lead direct-ID and list-level endpoint tests need a dedicated SQLite-compatible fixture; the Lead model contains a PostgreSQL-specific check expression.
- College Engagement record-level cases are not yet added.
- Trainer assignment, batch and session direct-ID tests need fixtures for their full related model graph.
- Document download/export endpoint behavior still needs HTTP tests with real document storage fixtures.
- Detailed Reports need representative database-backed tests for each report category, including export routes if present.
- Employee cross-assignment access to Lead and collaboration records needs dedicated service/HTTP tests; existing Lead service code has an Employee assignment filter for list operations.

## Execution status

Tests in this package have been added but not executed. No claim is made that runtime tests or the full backend suite pass. No database migration is included or required by this test-only update.
