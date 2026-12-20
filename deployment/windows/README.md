# IOFT CRM — Windows Server production foundation

This package contains the first production-configuration stage. It does not install IIS, URL Rewrite, Application Request Routing (ARR), PostgreSQL, Python, Node.js, or a Windows service manager. Those are separate server-provisioning steps.

## Included changes

- Environment-aware backend settings; API docs are disabled by default in production.
- Configurable private storage roots for profile photos, CRM documents, and trainer documents.
- Frontend API default changed to same-origin `/api/v1` (no production localhost URL).
- IIS `web.config` sample for `/api/*` reverse proxying to `127.0.0.1:8000` and React Router fallback.
- Windows directory/ACL initialization script and a single-worker Uvicorn startup script.

## Deployment layout

- Application: `C:\IOFT-CRM\app`
- Persistent data: `C:\IOFT-CRM\data`
- Frontend IIS site root: `C:\IOFT-CRM\app\frontend\dist`
- Backend listener: `127.0.0.1:8000` (not directly exposed to the office LAN)
- PostgreSQL: local/private database listener; do not expose it to the office LAN unless required by an approved architecture.

## Required IIS components

Install IIS, IIS URL Rewrite, and Application Request Routing (ARR). Enable ARR proxying at the server level. Copy `deployment\windows\web.config` into the frontend `dist` directory as `web.config` after the production frontend build. Configure the IIS site root to the `dist` directory. Bind the site to the approved internal hostname and HTTPS certificate when those are provided.

The API rewrite rule is intentionally first. It forwards `/api/...` to the loopback-only FastAPI listener. The SPA fallback serves `index.html` for client-side routes. Do not create an IIS virtual directory for private uploads.

## Environment and storage

1. Copy `.env.production.example` to the application root as `.env`.
2. Replace all placeholders, including the database password, JWT signing key, SMTP credentials, and sender address.
3. Set `CORS_ORIGINS` only if cross-origin browser access is intentionally used. Same-origin IIS proxying normally needs no CORS origins.
4. Run `scripts\windows\Initialize-IOFTCRM-Directories.ps1 -ServiceAccount 'DOMAIN\svc_ioftcrm'` from an elevated PowerShell session, substituting the real Windows service identity.
5. Keep the data directory outside the IIS site root and include all three private storage directories in the backup plan.

Generate a high-entropy `SECRET_KEY` using a secure password generator or Python `secrets.token_urlsafe(48)`. Never commit `.env` or send it in support archives.

## Backend process

Create the backend virtual environment on the target server, install the pinned backend requirements, and apply Alembic migrations during the approved database cutover. Start the backend using `scripts\windows\Start-IOFTCRM-Backend.ps1`. It binds only to `127.0.0.1`. Configure the approved Windows service/task mechanism to run this script under the dedicated service account and restart on failure.

Use one Uvicorn worker because the current FastAPI lifespan starts three background loops (follow-up reminders, document expiry, email outbox). Running multiple workers would start duplicate loops. A future architecture can move scheduled jobs to a dedicated worker process before scaling API workers.

## Not yet completed

This stage does not configure a Windows service, TLS binding, DNS, firewall rules, PostgreSQL production instance, automated backup schedule, log rotation/monitoring, or restore procedure. Those remain implementation stages before final testing and go-live. Do not expose the server publicly or consider deployment complete yet.

## Persistent application logging

The backend writes rotating application and error logs to:

`C:\IOFT-CRM\data\logs`

Configure `LOG_STORAGE_DIR=C:/IOFT-CRM/data/logs` in the production `.env`.
The Windows backend task identity must have Modify permission on this directory.
Do not include production logs or environment secrets in release packages.
