# IOFT CRM - Production Deployment Runbook

## 1. Production architecture

- Frontend: React + TypeScript, built with Vite.
- Backend: FastAPI + Uvicorn.
- Database: PostgreSQL.
- Web server: IIS.
- API reverse proxy: IIS URL Rewrite + ARR.
- Backend binding: 127.0.0.1:8000.
- No Docker or Docker Desktop.

## 2. Production directory structure

C:\IOFT-CRM\
    app\
        frontend\
            dist\
        backend\
            .venv\
        scripts\
            windows\
        deployment\
            windows\
        .env
    data\
        profile_photos\
        crm_documents\
        trainer_documents\
        logs\
        backups\

## 3. Required server components

Install and configure:

- Supported Windows Server version.
- Python version compatible with project dependencies.
- Node.js and npm for release builds, if building on server.
- PostgreSQL.
- IIS.
- IIS URL Rewrite.
- IIS Application Request Routing (ARR).

Enable ARR proxying in IIS.

## 4. Application configuration

Copy the production environment template to:

C:\IOFT-CRM\app\.env

Configure all required values securely:

- APP_ENV=production
- ENABLE_API_DOCS=false
- DATABASE_URL
- SECRET_KEY
- ACCESS_TOKEN_EXPIRE_MINUTES
- CORS_ORIGINS
- PROFILE_PHOTO_STORAGE_DIR
- CRM_DOCUMENT_STORAGE_DIR
- TRAINER_DOCUMENT_STORAGE_DIR
- LOG_STORAGE_DIR
- SMTP settings

Never commit or share the production .env file.

## 5. Database

1. Create the production PostgreSQL database.
2. Create a dedicated application database account.
3. Restrict database network access.
4. Configure credentials securely for the application and backup account.
5. Take a database backup before migration.
6. Review pending Alembic migrations.
7. Apply migrations only during an approved deployment window.

Do not use development database credentials in production.

## 6. Private storage permissions

Prepare the data directories using:

scripts\windows\Initialize-IOFTCRM-Directories.ps1

The application identity must have Modify access to required storage directories.

SYSTEM is the current scheduled-task identity in the provided scripts.
Confirm that this identity is approved and has all required permissions before registering tasks.

## 7. Backend deployment

1. Extract the release into C:\IOFT-CRM\app.
2. Create the backend virtual environment.
3. Install backend\requirements.txt.
4. Configure the production .env.
5. Review database migrations.
6. Start the backend using the Windows startup script.

Use one Uvicorn worker because the application starts background schedulers.

## 8. IIS frontend deployment

1. Configure the IIS site root as:
   C:\IOFT-CRM\app\frontend\dist
2. Install URL Rewrite and ARR.
3. Enable ARR proxying.
4. Ensure web.config is present in the frontend dist directory.
5. Configure the approved DNS hostname.
6. Configure HTTPS and a valid TLS certificate.
7. Allow inbound traffic only on approved web ports.

The IIS configuration forwards /api/* to 127.0.0.1:8000.

Do not expose port 8000 publicly.

## 9. Automatic backend startup

Review and register:

scripts\windows\Register-IOFTCRM-BackendTask.ps1

The scheduled task runs as SYSTEM.
Confirm application, environment, database and storage permissions before enabling it.

## 10. Daily backups

Review and register:

scripts\windows\Register-IOFTCRM-BackupTask.ps1

The backup script uses pg_dump and archives private uploaded files.

Configure PostgreSQL credentials securely for the scheduled-task identity.
Do not put database passwords in scripts.

Default backup retention: 14 days.

Backups should additionally be copied to an approved separate storage location.
A backup on the same server alone is not sufficient disaster recovery.

## 11. Recovery

Use:

scripts\windows\Restore-IOFTCRM-Database.ps1

Restore only into an approved recovery database.
Validate the backup and recovery procedure before relying on it.

Restore uploaded documents from the matching uploads archive.
Database and document backups should be coordinated to avoid inconsistent recovery.

## 12. Logging and monitoring

Application logs:
C:\IOFT-CRM\data\logs

Files:
- app.log
- error.log
- backend-startup.log
- backend-startup-error.log

Monitor:
- Backend availability.
- PostgreSQL availability.
- Disk capacity.
- Backup completion.
- Application errors.
- Windows scheduled-task status.

Protect logs because they may contain operational information.

## 13. Security checklist

- HTTPS enabled.
- Production SECRET_KEY securely generated.
- Database not publicly exposed.
- Backend bound to localhost.
- Private upload directories inaccessible through IIS static file serving.
- Least-privilege file permissions.
- Production API documentation disabled unless explicitly approved.
- Secrets excluded from Git and release archives.
- Database and file backups protected.
- Administrative accounts secured.
- Firewall rules reviewed.

## 14. Deployment acceptance

Before production handover, obtain approval for:

- Server and DNS.
- TLS certificate.
- Database credentials and migration window.
- SMTP configuration.
- Application service identity.
- Backup destination and retention.
- Recovery objectives and restore procedure.
- Monitoring and operational ownership.

Complete final functional, security, backup and recovery testing before opening access to users.
