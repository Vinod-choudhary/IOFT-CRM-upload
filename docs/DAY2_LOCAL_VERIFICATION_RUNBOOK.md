# IOFT CRM – Local Verification Runbook

This runbook is the next validation gate after the v13 static API audit. It deliberately uses the project's Windows virtual environment and existing frontend dependencies. It does not install packages, edit `.env`, run migrations against the working database, or use Docker.

## Before running

1. Open PowerShell in the project root (`IOFT-CRM`).
2. Confirm `backend\.venv\Scripts\python.exe` exists and was created from `backend\requirements.txt`.
3. Confirm `backend\.env` contains the project's existing `DATABASE_URL` and `SECRET_KEY` values. Do not paste secrets into chat or logs.
4. Confirm `frontend\node_modules` exists. If dependencies are not installed, run `npm ci` in `frontend` first.
5. Use a disposable/test database for test runs if the test suite performs writes. Do not point destructive tests at production data.

## Run

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\verify_local.ps1
```

The script runs, in order:

- Python version and dependency consistency (`pip check`)
- Backend source compilation
- Alembic migration-head listing (read-only)
- Complete backend pytest suite
- Frontend production build

It stops at the first failure and writes a timestamped log under `verification-logs\`.

## Important safeguards

- The script does not run `alembic upgrade`, reset databases, create users, or modify `.env`.
- It does not install or upgrade dependencies.
- It requires the project's own `.venv`; it will not silently use global Python.
- If `python-jose` or another declared dependency is missing, repair the project environment from the pinned requirements using the approved network/package source, then rerun.
- A passing compile or build is not equivalent to runtime/API/browser acceptance.

## Evidence to capture

Keep the generated log and report the first failing command plus its full error. For a complete sign-off, separately test login and role permissions, profile editing, trainer management, program → batch → session → assignment → attendance, lead → follow-up → conversion, document lifecycle, notifications, exports, and regional data isolation.
