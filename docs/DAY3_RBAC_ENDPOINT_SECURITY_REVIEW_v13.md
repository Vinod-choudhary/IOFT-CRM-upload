# Day 3 RBAC Endpoint Security Review – v13

## Scope of this pass

This pass tightens institution-contact authorization and adds a focused authorization regression suite. It does not claim that the suite has been executed.

## Institution contact authorization changes

`backend/app/modules/institutions/contact_routes.py` now authorizes the parent institution before every contact operation (create, list, detail, update, archive and restore):

- `ADMIN` and `MANAGEMENT`: organization-wide access.
- `REGIONAL_MANAGER`: access only when the institution matches one of the user's configured geographic scopes; missing or incompatible scopes fail closed.
- `EMPLOYEE`: access only when `institutions.assigned_employee_id` equals the authenticated user's ID.
- `TRAINER_COORDINATOR`: removed from the contact route allowlist until an explicit institution-assignment relationship and scope policy are available.
- Other roles: denied.

Unauthorized Employee and out-of-region Regional Manager requests return 404 to avoid confirming the existence of inaccessible institution records. Unsupported roles return 403 at the authorization helper; route-level role dependency prevents them from reaching the handler.

## Regression tests added

`backend/tests/test_institution_contact_rbac.py` covers:

1. Admin and Management organization-wide access.
2. Regional Manager access within and outside assigned geography.
3. Regional Manager with no configured scope (fail closed).
4. Employee access to assigned versus another employee's institution.
5. Trainer Coordinator exclusion from contact access.
6. Non-existent institution handling.

## Verification status

- Source changes: completed.
- Test cases authored: completed; **not executed**.
- Full backend suite: not executed.
- Frontend production build: not executed.
- Database migration: not required; existing assignment and geographic-scope columns/tables are used.
- ZIP integrity: checked during packaging.

## Remaining final-stage checks

- Run the focused test file in the project's supported Python environment.
- Run all backend tests and the frontend production build at the final verification stage.
- Add HTTP-level role matrix tests to verify 401/403/404 behavior through FastAPI dependencies, not only the authorization helper.
- Review whether the SRS grants Regional Managers contact write permission; this pass preserves the existing route's write capability while enforcing geography.
