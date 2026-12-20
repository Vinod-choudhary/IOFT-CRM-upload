# IOFT CRM — Source release notes

This package is a source-only implementation bundle for review and controlled application.

## Included implementation updates
- CSV/XLSX import support for institutions and leads.
- Trainer CSV/XLSX import preview and confirmation.
- Training batch CSV/XLSX import preview and confirmation.
- School partnership and college engagement import workflows.
- Current-page XLSX/PDF report exports.
- Permission-protected general audit CSV export.
- Windows Server production environment template and deployment runbook.

## Deployment target
Windows Server + IIS + FastAPI/Uvicorn + PostgreSQL. Docker is not used.

## Before GitHub publication
- Review all changes and the SRS coverage matrix.
- Never commit `.env`, uploaded documents, profile photographs, database backups, logs, or real user records.
- Rotate any credentials previously shared outside the server and issue a new production signing secret.
- Configure production values from `deployment/windows/.env.production.example` in the server's private `.env` file.
- Review the Windows scheduled-task identity and ACLs with IOFT before enabling tasks.

## Verification status
Per the agreed implementation-first workflow, automated tests and builds have intentionally not been run in this package. Perform the full verification pass only after implementation work is complete and before production release.
