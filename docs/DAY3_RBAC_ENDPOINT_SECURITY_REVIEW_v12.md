# IOFT CRM – Day 3 RBAC Endpoint Security Review (v12)

**Purpose:** Follow-up source review after v11 contact authorization changes. This document records source-level findings and the single permission adjustment in this package; it is not runtime certification.

## 1. Notification role alignment

- Added `REGIONAL_MANAGER` to `NOTIFICATION_ROLES` in `backend/app/modules/notifications/routes.py`.
- The notification handlers do not accept a caller-supplied recipient user ID. They pass `current_user.id` to list, unread-count, preferences, read, unread, read-all and clear service operations.
- The service queries notification rows by `recipient_user_id` and, for single-item actions, filters by both notification ID and recipient ID. This preserves per-user isolation while allowing Regional Managers to use their own notification inbox.
- `INSTITUTIONAL_COORDINATOR` remains excluded; this package does not invent a permission grant for that role.

## 2. Existing institution-level controls rechecked

- **Leads:** detail reads use `get_lead_or_404` and apply the linked Institution geographic check for Regional Managers. List queries join Institution and apply `apply_geographic_scope`. Create/update paths validate linked institution scope. Employee list/detail restrictions are assignment-based.
- **Collaborations:** collection queries join Institution and apply geographic scoping; individual partnership/engagement lookups use `_get_scoped_collaboration`; create/update paths validate the parent institution. Nested academic-year operations must continue resolving and authorizing their parent partnership.
- **Reports:** Regional Manager is included in report route access and in the report permission map. Institution-linked report queries use geographic scoping or dashboard statistics that apply the same scope. This is source inspection only; report-by-report data fixture verification remains pending.
- **Documents:** authorization remains in the service layer and checks linked CRM records. Do not replace these checks with authentication-only route dependencies.
- **Institution contacts:** v11 introduced parent-Institution authorization. Keep the helper applied to every list/detail/create/update/archive/restore path.

## 3. Remaining verification before sign-off

1. Run notification API tests proving Regional Manager can access their own inbox and cannot read, mutate or clear another user's notification.
2. Run cross-region lead, collaboration, document and report tests, including nested academic-year IDs and export endpoints.
3. Run all contact operations against both in-region and out-of-region institutions for Regional Managers, and assigned/unassigned institutions for Employees.
4. Run the full backend test suite and frontend production build only at the final verification stage.

## 4. Execution status

- Source inspection: performed for notification, lead, collaboration, report and document authorization paths.
- Code change: Regional Manager notification role added; no database migration required.
- Tests/build: not run in this progress package.
- Release status: not certified.
