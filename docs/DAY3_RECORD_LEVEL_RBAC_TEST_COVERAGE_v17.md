# Day 3 – Record-level RBAC coverage (v17)

## Added regression tests

`backend/tests/test_geographic_record_access_rbac.py` adds database-backed tests against the real `Institution`, `User`, `Role`, and `UserGeographicScope` models and the shared geographic-access/document-authorization services.

Coverage added:

- Regional Manager sees institutions within any of multiple assigned geographic scopes.
- Regional Manager direct record access outside assigned geography returns 404.
- Missing Regional Manager scope returns no records (fail closed).
- Employee document access is limited to institutions assigned to that employee.
- Regional Manager document access follows the linked institution's geographic scope.

Existing HTTP contact tests continue to cover Employee and Regional Manager cross-record denial for all six contact operations. Existing HTTP module matrix tests cover role-level denial for an unassigned Institutional Coordinator.

## Important coverage boundary

This update does **not** claim full record-level HTTP coverage for every module. Leads, Collaborations, Training, Documents, and Reports still require endpoint-level positive/negative fixtures for both Regional Manager and Employee roles. The tests above cover the shared geographic helper and document record authorization, not every route, export, detail endpoint, or mutation path.

## Execution status

- Tests added: yes.
- Tests executed: no.
- Backend suite: pending.
- Frontend build: pending.
- Database migration: not required.
