# IOFT CRM – Administrator-Mediated Password Recovery

## Recovery methods

- Management, Regional Manager, Institutional Coordinator, Employee, Trainer Coordinator and Trainer accounts may request recovery through either administrator email or the CRM notification inbox.
- Admin accounts may request recovery through administrator email only.
- Only an authenticated active `ADMIN` account can view, approve and complete a reset.
- Email and CRM notifications both point to the same administrator-only request review screen. An administrator must sign in before viewing or resetting an account.

## Workflow

1. The user opens **Forgot password?** from the login page and enters the account email.
2. The UI requests the allowed recovery methods for that account.
3. The user chooses a method and submits the request.
4. The backend routes the request to every active `ADMIN` account using the encrypted email outbox or the in-app notification service.
5. An administrator opens the request from the email link or CRM notification.
6. The administrator sets and confirms a new password.
7. The backend hashes the password, marks the request complete, increments `token_version`, and records an audit event.

## Security controls

- Public submission returns a generic response and does not confirm whether an account exists.
- Requests are limited to three per user and ten per source IP in a rolling 30-minute window.
- Requests expire after 24 hours.
- Only active administrators can access request details or complete a reset.
- Passwords are validated against the existing eight-character minimum and bcrypt's 72-byte maximum.
- Passwords are hashed; plaintext passwords are not stored or written to audit logs.
- Existing sessions are invalidated by incrementing the user's JWT `token_version`.
- Request and completion events are audited.
- Reset requests do not expose a password-reset secret in URLs or email. Email links open the authenticated administrator review page.

## Configuration

Set `FRONTEND_BASE_URL` in the root `.env` to the public CRM frontend origin. The default is `http://localhost:5173` for local development. Existing SMTP variables and the existing email dispatcher are reused.

## Database migration

From the `BACKEND` directory, after verifying that the backend is connected to the designated `ioft_crm` database:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

The migration creates `password_reset_requests`. Do not run it against production until the feature has passed testing and deployment is approved.

## Routes

- `POST /api/v1/auth/password-recovery-options`
- `POST /api/v1/auth/forgot-password`
- `GET /api/v1/auth/password-reset-requests` (ADMIN)
- `GET /api/v1/auth/password-reset-requests/{request_id}` (ADMIN)
- `POST /api/v1/auth/password-reset-requests/{request_id}/reset` (ADMIN)

## Verification checklist

- Admin account sees only email recovery.
- Non-admin account sees email and CRM notification recovery.
- Unknown/inactive accounts receive the generic submission response.
- Email requests are queued for all active administrators.
- CRM notification requests appear for all active administrators.
- Non-admin users cannot access the request list, detail or reset endpoints.
- Expired requests cannot be completed.
- Repeated requests are throttled.
- Successful reset updates the hash, increments token version, and invalidates previous sessions.
- The email dispatcher successfully sends queued messages when SMTP is configured.

