# Day 3 HTTP RBAC Test Coverage – v16

## Scope added

Added `backend/tests/test_module_http_rbac_matrix.py`. It mounts the real FastAPI routers for Institutions, Leads, Collaborations, Training, Documents and Reports, then sends HTTP GET requests using an `INSTITUTIONAL_COORDINATOR` account.

The test asserts that the role is rejected with HTTP 403 on each module's collection/read entry point. This verifies the HTTP routing/dependency boundary for a role that has no implemented institution-assignment relationship and must not receive broad access by assumption.

## Existing HTTP tests retained

- Institution contacts: employee assignment, Regional Manager geographic scope, missing geographic scope and Trainer Coordinator denial.
- Notifications: recipient isolation and role denial.
- User management: non-admin denial and Admin access.

## Test execution status

The new test file has been added but has **not** been executed in this packaging step. No test pass is claimed. The full backend suite, frontend production build, and positive-path authorization tests remain part of final verification.

## Important coverage boundary

This matrix checks role-level denial only. It does not prove record-level geographic isolation for every module. Separate positive/negative record-scope tests are still required for Institutions, Leads, Collaborations, Training, Documents and Reports, especially for Regional Managers and Employees.
