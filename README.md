# IOFT CRM

IOFT CRM is a web application for managing institutions, leads and follow-ups,
trainers, training programs, assignments, collaborations, users, and reports.

## Technology

- Frontend: React, TypeScript, Vite, Tailwind CSS
- Backend: FastAPI, SQLAlchemy, Alembic
- Database: PostgreSQL
- Authentication: JWT with role-based authorization

## Repository layout

- `frontend/` - React application
- `backend/app/` - FastAPI application and domain modules
- `backend/migrations/` - Alembic database migrations

## Local setup

### 1. Configure PostgreSQL and environment

Create a PostgreSQL database for the application, then copy `.env.example` to
`.env` in the repository root and set `DATABASE_URL` to match your local
database. Generate a unique signing key and put it in `SECRET_KEY`. Set
`CORS_ORIGINS` to a comma-separated list of exact frontend origins (without
wildcards):

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Do not commit `.env` or use the example signing key outside local setup.

### 2. Install backend dependencies and migrate the database

From the repository root in PowerShell:

```powershell
Set-Location backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\alembic.exe upgrade head
```

The migration command creates or updates the schema. Seed the supported roles,
then create the first administrator interactively:

```powershell
.\.venv\Scripts\python.exe -m app.database.seed_roles
.\.venv\Scripts\python.exe -m app.database.create_admin
```

Start the API from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API documentation is available at `http://127.0.0.1:8000/docs`; the health
endpoint is `http://127.0.0.1:8000/health`.

### 3. Install and start the frontend

In a second terminal:

```powershell
Set-Location frontend
npm.cmd ci
Copy-Item .env.example .env
npm.cmd run dev
```

Open the URL printed by Vite (normally `http://localhost:5173`). The frontend
API client reads `VITE_API_BASE_URL` from `frontend/.env`. By default, the API
base URL is `http://127.0.0.1:8000/api/v1`.

## Environment variables

| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | Yes | SQLAlchemy PostgreSQL connection URL. |
| `SECRET_KEY` | Yes | Unique random JWT signing key; never commit the real value. |
| `ALGORITHM` | No | JWT signing algorithm; defaults to `HS256`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | JWT lifetime in minutes; defaults to `30`. |
| `CORS_ORIGINS` | No | Comma-separated exact browser origins; defaults to the two local Vite origins. |
| `VITE_API_BASE_URL` | No | Frontend API base URL in `frontend/.env`; defaults to the local FastAPI URL. |

## Validation commands

Run these from their respective directories:

```powershell
# frontend/
npm.cmd run build
npm.cmd run lint

# backend/
.\.venv\Scripts\python.exe -m compileall -q app migrations
```

Database migrations can be rendered for review without connecting to or
changing a database:

```powershell
# backend/
.\.venv\Scripts\alembic.exe upgrade head --sql
```

### Latest global-search validation

- Frontend ESLint passed.
- Frontend TypeScript production build passed. Vite emitted a large-bundle
  advisory (>500 kB); the build completed successfully.
- Backend `python -m compileall -q backend\app` passed.
- FastAPI runtime import and route-registration verification could not run:
  the sandbox denied read access to the installed FastAPI package. No live
  database or API search request was performed.

## Roles

The application seeds the `ADMIN`, `MANAGEMENT`, `EMPLOYEE`,
`TRAINER_COORDINATOR`, and `TRAINER` roles. API authorization is enforced by
backend dependencies; frontend route and control visibility is supplementary.

## Global search

The authenticated Topbar search calls `GET /api/v1/search/?q=<query>&limit=5`.
Queries must contain 2–100 characters; `limit` is bounded from 1 to 10 results
per category. The response groups matches by institutions, institution
contacts, leads, trainers, training programs, batches, and collaborations.
Selecting a result opens its record details in the corresponding CRM module.

Search excludes archived institutions and contacts. It applies the existing
employee lead-assignment scope and trainer program/batch assignment scope.
Available result categories follow each role's current navigable modules:

| Role | Searchable categories |
|---|---|
| Admin, Management | All supported categories |
| Employee | Institutions, contacts, and assigned leads |
| Trainer Coordinator | Institutions, contacts, trainers, training programs, batches, and collaborations |
| Trainer | Assigned training programs and batches |

No schema or migration changes are required for search.

## Notes

- Keep the root `.env` private; `.gitignore` excludes it.
- Keep `frontend/.env` private as well; only expose non-secret `VITE_` values
  to the browser. The frontend API URL must use the deployed HTTPS endpoint in
  production.
- Production deployment still requires an HTTPS reverse proxy, production
  `DATABASE_URL` and `SECRET_KEY`, restricted `CORS_ORIGINS`, database backup
  and restore procedures, and an operational database health check. The
  application's `/health` endpoint currently checks the API process, not its
  PostgreSQL connection.
- The database migration command and role/admin setup modify the configured
  database. Confirm the target database before running them.
- Frontend build and lint commands are provided; automated test scripts are
  not currently configured in the frontend package.