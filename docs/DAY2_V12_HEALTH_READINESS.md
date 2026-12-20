# Day 2 v12 – API Health and Database Readiness

## Change

The `/health` endpoint now performs a lightweight database connectivity probe (`SELECT 1`) before returning HTTP 200. This prevents the API from reporting `healthy` when the application process is running but its configured database is unreachable.

## Responses

- `200`: `status=healthy`, `database=connected`.
- `503`: `status=unhealthy`, `database=unavailable`.
- Both responses include application/version/timestamp and `Cache-Control: no-store`.
- Database exceptions are logged server-side; exception details are not returned to clients.

## Operational note

This is a readiness check, not a schema/migration check. It confirms connectivity only; it does not prove that every migration is applied or that every workflow is functioning.

## Verification status

Python compilation and package integrity are checked during packaging. Automated tests, frontend build, live PostgreSQL connectivity, API requests, and browser workflows have not been run for this package.
