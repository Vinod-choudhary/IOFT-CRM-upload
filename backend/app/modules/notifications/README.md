# Notifications

The in-app notification store supports the personal inbox and automatic
follow-up reminders. Notifications remain in-app only; email, WhatsApp, and
SMS delivery are not implemented.

## Model

`Notification` stores `id`, `recipient_user_id`, `title`, `message`,
`category`, optional `related_entity_type` and `related_entity_id`, `status`,
`is_read`, `created_at`, optional `read_at`, and an optional unique `dedupe_key`.
Notifications are owned by a
user; `ACTIVE` rows appear in the inbox and `CLEARED` rows are retained but
hidden from the personal view. Read state and `read_at` are constrained to
remain consistent.

## API

All endpoints are under `/api/v1/notifications` and require the existing JWT
authentication and RBAC role dependencies.

- `GET /` — paginated current-user inbox (`skip`, `limit`; max limit 100).
- `GET /unread-count` — current-user unread count.
- `PATCH /{notification_id}/read` — mark one as read.
- `PATCH /{notification_id}/unread` — mark one as unread.
- `PATCH /read-all` — mark all active current-user notifications as read.
- `DELETE /{notification_id}` — clear from the inbox without deleting the row.

The recipient is always derived from the authenticated user. A notification
that is missing, cleared, or belongs to someone else returns `404`.

## Migration

Apply with `alembic upgrade head` from `backend/` after configuring
`DATABASE_URL`. Revision `47dca94b2e31` adds the notification inbox table.
Revision `8d2c4a71b9e3` adds a nullable unique key used to prevent repeated
generated reminders. Do not apply migrations automatically during application
startup.

## Follow-up reminders

The application lifespan starts a background reminder loop that runs
immediately and then every 15 minutes. Database work runs in a worker thread,
and reminder rows commit transactionally with their notification inserts.
The database uniqueness constraint and PostgreSQL `ON CONFLICT DO NOTHING`
make repeated runs safe across restarts and multiple application workers.

Dates use the CRM's `Asia/Kolkata` business timezone. Upcoming reminders are
created for follow-ups scheduled on the next local calendar day; due-today
reminders are generated for the current local day; overdue reminders are
generated once after the scheduled timestamp passes. Employees receive
upcoming, due-today, and overdue reminders for their assigned follow-ups.
Active `ADMIN` and `MANAGEMENT` users receive overdue reminders, matching
their existing global follow-up access. Follow-up reassignment and completion
notifications are inserted in the same transaction as the existing activity
update.

Reminder notifications refer to the follow-up itself. Lead or institution
names appear in a message only when the recipient's existing role or ownership
permits that reference. The current user/institution schema has no regional
manager assignment policy; management follow-up access is global in the
existing application.

## Frontend integration

The existing Topbar uses the shared Axios API client for authenticated inbox
and unread-count requests. It supports pagination, read/unread actions,
mark-all-read, clear, and deep links for supported CRM entity types.
