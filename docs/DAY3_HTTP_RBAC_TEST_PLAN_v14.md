# Day 3 HTTP-Level RBAC Regression Coverage — v14

## Scope

Added `backend/tests/test_institution_contact_http_rbac.py`. Unlike the service/helper tests, these cases issue HTTP requests through FastAPI's ASGI test client and exercise the actual contact route dependencies and handlers.

## Covered route operations

The shared operation matrix exercises all six institution-contact endpoints:

- `POST /institutions/{institution_id}/contacts`
- `GET /institutions/{institution_id}/contacts`
- `GET /institutions/{institution_id}/contacts/{contact_id}`
- `PUT /institutions/{institution_id}/contacts/{contact_id}`
- `PATCH /institutions/{institution_id}/contacts/{contact_id}/archive`
- `PATCH /institutions/{institution_id}/contacts/{contact_id}/restore`

## Negative authorization scenarios

| Role | Scenario | Expected HTTP status |
|---|---|---:|
| Employee | Requests contacts under an institution assigned to another employee | 404 |
| Regional Manager | Requests contacts under an institution outside assigned geography | 404 |
| Regional Manager | Has no geographic scope configured | 404 |
| Trainer Coordinator | Calls a contact endpoint despite not being in the route allowlist | 403 |

The test app overrides only database and authenticated-user dependencies. It retains the real `require_roles` dependencies, contact router, authorization helper, and HTTP request/response path.

## Test setup

Install test dependencies from the backend directory:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
```

Run this focused test file:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_institution_contact_http_rbac -v
```

Run the complete backend unittest suite during the final verification stage.

## Execution status

- HTTP-level test cases: added; not executed in this packaging pass.
- Full backend suite: pending final verification.
- Frontend production build: pending final verification.
- Database migration: not required for these tests.
