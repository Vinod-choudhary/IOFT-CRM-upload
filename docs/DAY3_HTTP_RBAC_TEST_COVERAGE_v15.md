# Day 3 RBAC – HTTP Regression Coverage v15

## Scope of this update

This update extends the HTTP-level regression suite beyond Institution Contacts. It adds isolated FastAPI `TestClient` coverage for Notifications and User Management, using an in-memory SQLite database and dependency overrides. Tests are authored but intentionally not executed during this implementation pass.

## New HTTP test files

### `backend/tests/test_notification_http_rbac.py`

Covers:
- Notification listing and unread counts are scoped to the authenticated recipient.
- A different user cannot mark another user's notification read/unread or clear it; service returns 404 and the original row remains unchanged.
- Notification preferences are stored per user.
- A role outside `NOTIFICATION_ROLES` is rejected with 403.

### `backend/tests/test_user_management_http_rbac.py`

Covers:
- Non-admin users cannot list users, list roles, view another user, or inspect geographic scopes.
- Admin can list users and roles.

## Existing HTTP coverage retained

`backend/tests/test_institution_contact_http_rbac.py` continues to cover all six institution-contact operations for Employee, Regional Manager, Regional Manager without a scope, and Trainer Coordinator.

## Route-level source review

| Module | Source-level control observed | Remaining verification |
|---|---|---|
| Institutions | Explicit read/write/status role sets; service applies geographic scope | Cross-region CRUD HTTP tests |
| Leads | Explicit read/write/assignable role sets; service applies geographic scope | Cross-region and assignment ownership HTTP tests |
| Collaborations | Explicit role sets; service checks linked institution scope | Cross-region CRUD HTTP tests |
| Training | Explicit read/write role sets; service scopes programs, batches, sessions and trainer assignments | Cross-trainer and cross-region HTTP tests |
| Documents | Routes authenticate; service enforces role and linked-record authorization | Cross-record upload/download/version HTTP tests |
| Reports | Explicit report role allowlist; service applies role-specific report permissions and geography | Per-report-type result leakage tests |
| Notifications | Explicit role allowlist; all operations pass authenticated user ID to service | New recipient-isolation HTTP tests |
| User Management | User/role/geographic-scope administration is Admin-only | New non-admin HTTP guard tests |
| Audit | Read endpoints are Admin/Management-only | HTTP denial/allowance tests still needed |

## Security constraints retained

- Institutional Coordinator is not granted broad institution/contact access without a real assignment/scope relationship.
- Regional Manager data must remain restricted to assigned geographic scopes.
- Employee record access must remain assignment-scoped where supported.
- Notification IDs are never sufficient to access another user's notification; recipient identity is part of every service lookup.
- Frontend route hiding is not a substitute for backend authorization.

## Execution status

- Test files added: yes.
- Test execution: pending final verification stage.
- Full backend test suite: not run.
- Frontend production build: not run.
- Database migration: none required by this test-only update.
- No runtime pass/fail claim is made in this document.

## Next verification batch

Add HTTP-level coverage for Institution, Lead, Collaboration, Training, Document and Report endpoints. Then execute the complete backend suite and frontend production build, fix observed failures, and record exact command output.
