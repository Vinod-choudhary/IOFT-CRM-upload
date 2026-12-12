# Local PostgreSQL and Alembic Audit

**Audit date:** 2026-12-09  
**Database name:** `ioft_crm`  
**Scope:** Read-only inspection only. No database rows or schema were changed.

## Executive summary

| Check | Result |
|---|---|
| PostgreSQL service status | **Reported running by the user:** `postgresql-x64-18`. Service state was not independently queried. |
| Database connectivity | **Fail in this sandbox.** The application-configured connection was denied by Windows before PostgreSQL accepted it. |
| Current database Alembic revision | **Reported by the user:** `0837f5da47a4` (the repository head); not independently read from the database. |
| Available migration heads | **One:** `0837f5da47a4`. |
| Migration graph | **One linear chain; no branch or multiple-head conflict found.** |
| Pending migrations | **None expected if the reported database revision is accurate.** This could not be independently verified. |
| SQLAlchemy model registration | **19 models/tables registered.** |
| Static model-to-migration comparison | **19/19 table names, column names, and 32/32 FK column pairs match.** |
| Live database schema comparison | **Not performed.** Connection was denied before catalog queries could run. |
| Backend import/startup | **Application import succeeds** and registers its route groups. |
| HTTP health endpoint | **Not verified over the network.** Requests to localhost could not connect; the in-process handler itself returns `status: healthy`. |

No `alembic upgrade`, `downgrade`, or `revision` command was run. No business records were created, changed, or deleted.

## Environment configuration

The root `.env` was inspected without printing credential values. It contains:

- `DATABASE_URL`
- `SECRET_KEY`
- `ALGORITHM`
- `ACCESS_TOKEN_EXPIRE_MINUTES`

The parsed database endpoint is `postgresql+psycopg` at `localhost:5432`, database `ioft_crm`. Username and password were not displayed. `CORS_ORIGINS` is not present in this `.env`; the backend configuration uses its local-origin default.

## PostgreSQL service and connectivity

### Service status

The PostgreSQL service state could not be established. An earlier PowerShell service query failed with:

> Cannot open Service Control Manager on computer '.'. This operation might require other privileges.

This is an access limitation, not evidence that PostgreSQL is stopped. The service check was not retried.

### Connectivity

The application-configured, read-only connection was attempted in this audit and failed before any SQL query ran:

```text
OperationalError: connection failed: connection to server at "127.0.0.1",
port 5432 failed: Permission denied (0x0000271D/10013)
```

The driver reported the same permission-denied result for both `::1` and
`127.0.0.1` after resolving `localhost`. The exact failure is an OS-level
permission denial from this sandbox, not evidence that PostgreSQL is stopped
or that the configured credentials are invalid. No database rows were read or
changed by this attempt.

The user reports that the service is running and that the database revision is
`0837f5da47a4`. Those facts match the configured endpoint and the repository's
sole migration head, but could not be independently confirmed. Server version,
authentication, database permissions, physical tables, and the contents of
`alembic_version` remain unverified here.

The `.env` URL is syntactically parseable, but that does not prove that the configured server is running or that the credentials/database are valid.

## Alembic history

Offline Alembic inspection reports one head, with this seven-revision linear chain:

| Order | Revision | Purpose |
|---:|---|---|
| 1 | `056d4054ddb3` | Initial IOFT CRM schema |
| 2 | `05acf63b6005` | Audit logs |
| 3 | `b8bba4346f09` | Revoked JWT tokens |
| 4 | `c088e919ccef` | User token version |
| 5 | `f16f2122501c` | Expanded institution management |
| 6 | `1e4a96889522` | Institution contact archiving |
| 7 | `0837f5da47a4` | Expanded institution contact details (**head**) |

The revision parents form a single chain from the base revision to the head; no missing parent, branch, or multiple head was reported by Alembic's offline `history`, `heads`, and `branches` commands.

The user-reported database revision is `0837f5da47a4`, equal to the repository
head. If that report is current, no migrations are pending. The database value
and exact pending count could not be independently queried. No migration
operation was run.

## Model registration and static schema consistency

`backend/app/database/models.py` exports 19 model classes, and importing it registers 19 tables in `Base.metadata`:

`audit_logs`, `batches`, `college_details`, `college_engagements`, `follow_ups`, `institution_contacts`, `institutions`, `leads`, `revoked_tokens`, `roles`, `school_details`, `school_partnerships`, `trainer_assignments`, `trainer_availability`, `trainer_skills`, `trainers`, `training_programs`, `training_sessions`, `users`.

A read-only static comparison of the migration upgrade operations against SQLAlchemy metadata found:

- 19 migration-defined tables and 19 model tables, with matching names.
- Matching column-name sets for those tables.
- 32 migration-defined foreign-key column pairs and 32 model foreign-key pairs, with matching source and target columns.
- No migration-only or model-only table, column, or FK pair in that comparison.

This comparison is based on repository source, not a live PostgreSQL catalog.
It does not establish that migrations were applied or verify the live column
types, nullable flags, primary keys, indexes, unique/check constraints, FK
names, or referential actions.

`backend/migrations/env.py` contains a comment saying it registers “all 15 models”; the current registry contains 19. The file imports `app.database.models`, and runtime metadata registration confirms all 19 are present. The comment is stale documentation, not a reported missing-model issue.

## Backend startup and health

- Importing `app.main` with `backend/.venv` succeeded and registered the application route groups.
- Calling the `health_check` handler directly returned `status: healthy`. This handler reports API-process health only and does not check PostgreSQL.
- An HTTP GET to `http://127.0.0.1:8000/health` failed with `Unable to connect to the remote server`.
- A temporary isolated Uvicorn process imported the application, but its health request on a temporary loopback port also could not connect. The temporary process was stopped; no application process on the normal port was changed.
- The installed Starlette `TestClient` could not run because its runtime reported that the `httpx2` package is required. No package was installed and no dependency manifest was changed.
- A database-backed `SELECT` was not executed: the SQLAlchemy connection failed before reaching PostgreSQL with the permission-denied error above.

The available evidence confirms Python import and route registration, but does **not** confirm a reachable HTTP listener or a database connection. The localhost request failure could mean that the application is not listening, or that sandbox loopback access is restricted.

## Safest next steps

1. The user has confirmed service `postgresql-x64-18` is running. To complete independent verification, allow this sandbox to access the local Windows service manager, or perform the read-only service check in an environment that can access it.
2. Allow the sandbox to connect to `localhost:5432`, or run the checks from a permitted host environment using the existing `.env`. Do not print or copy its credentials.
3. Read the database revision with `SELECT version_num FROM alembic_version;` or run `alembic current` from `backend/`. Confirm it is `0837f5da47a4`.
4. Run `alembic check` only after connection access is available; it performs a live metadata comparison but does not apply migrations. Review any reported differences before making changes.
5. If the live catalog differs from models or the database is behind the head, review the exact schema/data impact with the database owner and take the normal backup. Do not run migration commands until separately approved.
6. To verify HTTP health, run the backend in its intended local environment and request `/health`. Separately verify a database-backed read query; `/health` currently does not include a database readiness check.

## Repository safety

The existing uncommitted changes were preserved. This audit added only `DATABASE_AUDIT.md`; it did not edit application source, `.env`, migration files, or database state.
