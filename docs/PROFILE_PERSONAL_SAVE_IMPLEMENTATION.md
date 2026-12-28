# My Profile — persistent personal information

## Root cause

The Personal Information form in `frontend/src/pages/Profile.tsx` updated only React state. Its save handler did not call an API, and the page did not load personal contact fields for non-trainer roles. Consequently, values appeared on screen temporarily but were lost after navigation or refresh.

## Implemented flow

- Frontend loads the signed-in account's personal fields from `GET /api/v1/auth/me` for every role.
- Save sends the complete form to `PATCH /api/v1/auth/me`.
- Backend validates the input, updates only the authenticated user's own `users` row, commits the transaction, refreshes the row, and returns the saved values.
- `AuthContext.refreshUser()` refreshes the global account state after a successful save, keeping the top bar, avatar label, and profile page consistent.
- The existing profile-photo endpoints and trainer professional profile endpoints remain separate and unchanged.

## Persisted fields

`users` now stores `phone`, `alternate_phone`, `city`, `state`, `country`, and `address`. `full_name` continues to use the existing `users.full_name` column. The migration backfills the new contact fields from a linked trainer record only where the corresponding user field is empty.

## Authorization boundaries

The self-service API does not accept email, role, account status, password, permissions, or administrative metadata. It always derives the target user from the authenticated session; a caller cannot submit another user's ID. Trainer full-name and primary-phone changes remain blocked in this endpoint and must continue through the existing identity verification and administrator approval workflow. Trainers can still edit the other personal contact fields permitted by this endpoint.

## Files changed

- `frontend/src/pages/Profile.tsx`
- `frontend/src/context/AuthContext.tsx`
- `backend/app/modules/users/user.py`
- `backend/app/modules/auth/schemas.py`
- `backend/app/modules/auth/routes.py`
- `backend/migrations/versions/20261223_usr001_user_personal_profile_fields.py`
- `backend/tests/test_auth_my_profile.py`

## Database migration — mandatory target check

This project uses `ioft_crm` as its only working/test database. Do not run this migration against `ioft_crm_test` or any other database.

1. Activate the project's existing backend virtual environment and open the backend directory.
2. Verify the active database name using the same PostgreSQL credentials/configuration used by the backend:

   ```sql
   SELECT current_database();
   ```

3. Continue only if the result is exactly `ioft_crm`.
4. Run:

   ```powershell
   alembic heads
   alembic upgrade head
   alembic current
   ```

   The expected single migration head is `usr00120261223` after this source update.
5. Confirm the migration is current and that the six personal profile columns exist on `users` before testing the UI.

Do not edit `.env` based on this document and do not paste database credentials or access tokens into chat.

## Verification

From `backend` with the project's normal dependencies installed:

```powershell
python -m pytest -q tests/test_auth_my_profile.py tests/test_profile_photos.py
```

From `frontend`:

```powershell
npm run build
```

Then sign in with a non-trainer account, edit the personal information, save, refresh the browser, and verify the values remain. Repeat with Management, Employee, Coordinator, and Trainer accounts. For Trainer, confirm full name and primary phone are read-only in this form while permitted contact fields save successfully. Finally verify that another user's profile cannot be changed through this endpoint.

## Validation performed in the packaging environment

- Python source compilation completed for the changed backend modules, migration, and new test module.
- Alembic graph validation completed; the source now reports one head: `usr00120261223`.
- Full pytest execution and frontend production build could not be completed in this packaging environment because the runtime does not contain the project's full Python dependencies (`psycopg`, `python-jose`) and package installation is unavailable. No connection to any database was opened and no database migration was executed here.
