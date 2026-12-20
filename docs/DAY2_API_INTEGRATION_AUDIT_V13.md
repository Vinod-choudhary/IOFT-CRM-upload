# IOFT CRM – Day 2 API Integration Audit (v13)

Date: 17 December 2026  
Scope: Static review of the v12 source tree; no production database or browser session was available.

## 1. API registration review

The central FastAPI application registers the following module routers under `/api/v1`:

- Authentication and user management
- Institutions and institution contacts
- Leads, follow-ups, and lead conversion
- Trainers and profile photographs
- Training programs, batches, sessions, assignments, and attendance
- Collaborations
- Dashboard and reports
- Document management
- Audit/activity, notifications, and global search

The system endpoints `/`, `/health`, `/api/v1/info`, and OpenAPI documentation are registered separately. This confirms central router registration in source; it does not prove that every route can execute against a live database.

## 2. Frontend/backend contract spot-check

Compared frontend Axios calls against backend route declarations for the highest-traffic workflows:

| Workflow | Frontend contract | Backend route family | Static result |
|---|---|---|---|
| Trainer self profile | `/trainers/me` | `/trainers/me` | Match |
| Trainer self skills | `/trainers/me/skills/` | `/trainers/me/skills/` | Match |
| Trainer self availability | `/trainers/me/availability/` | `/trainers/me/availability/` | Match |
| Trainer self qualifications | `/trainers/me/qualifications` | `/trainers/me/qualifications` | Match |
| Training programs | `/training/programs` | `/training/programs` | Match |
| Training batches | `/training/batches` | `/training/batches` | Match |
| Training sessions | `/training/sessions` | `/training/sessions` | Match |
| Session attendance | `/training/sessions/{id}/attendance` | `/training/sessions/{id}/attendance` | Match |
| Trainer assignment confirmation | `/training/assignments/{id}/confirmation` | `/training/assignments/{id}/confirmation` | Match |
| Reports availability/summary | `/reports/available`, `/reports/summary` | Report router | Match |
| User geographic scopes | `/users/{id}/geographic-scopes` | User router | Match |

This is a static route-family check. Dynamic query parameters, payload schemas, authorization outcomes, and response serialization still require runtime tests.

## 3. Health/readiness implementation

`GET /health` now executes `SELECT 1` using the configured SQLAlchemy engine. It returns 200 only when the database probe succeeds and 503 when SQLAlchemy reports a database error. Responses include `Cache-Control: no-store`. This is a database readiness probe, not a full dependency/worker health check.

## 4. Verification performed

- Python source compilation: performed separately for the release.
- ZIP archive integrity: performed separately for the release.
- Pytest collection was attempted with temporary process-level `DATABASE_URL` and `SECRET_KEY` values. Collection reached the trainer tests but stopped because `python-jose` is not installed in the execution environment (`ModuleNotFoundError: jose`).
- Initial collection without those environment variables also demonstrated that the backend intentionally refuses to initialize without `DATABASE_URL` and `SECRET_KEY`.

No dependency was installed and no project `.env` file was changed during this audit.

## 5. Required runtime validation before sign-off

1. Run the backend using the project's own `.venv` and configured `.env`.
2. Apply pending Alembic migrations against a disposable database first; verify the migration head before touching the working database.
3. Run the complete backend test suite after confirming the declared requirements are installed.
4. Build the frontend with the project's installed Node dependencies.
5. Exercise login/logout, role-specific profile editing, trainer skills/availability/qualifications, program → batch → session → assignment → attendance, lead → follow-up → conversion, document upload/version/download, notifications, reports, and geographical restrictions.
6. Verify negative authorization cases with two users from different regions and with different roles.

## 6. Release boundary

This v13 package is based on the v12 integration release tree. It does not claim to include every separately uploaded document-management patch archive. Those archives must be explicitly consolidated and reconciled before calling the result a complete project release.
