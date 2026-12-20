# IOFT CRM — Phase 5 Stage 4: Report Export Security Regression Tests

This patch adds automated regression coverage for the centralized report export service delivered in Stage 1–3.

## Covered scenarios
- CSV, XLSX and PDF output signatures/content.
- CSV and XLSX spreadsheet-formula neutralization.
- Successful `REPORT_EXPORT` audit records with format, count and success status.
- Page export pagination and date/status filter forwarding.
- Permission denial before records are fetched or audit entries are written.
- Invalid format rejection without export/audit activity.
- The configured all-record export safety cap.

## Included file
- `backend/tests/test_report_export_security.py`

## Install
Extract this patch into the CRM project root. It adds one test file and does not replace application source files or change the database schema.

## Run
From the `backend` directory:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_report_export_security
```

The tests require the Stage 3 export implementation and its dependencies (`openpyxl`, `reportlab`) to already be installed.

## Verification status
This is a test-suite delivery, not a claim that the user's local application has passed these tests. Run them in the project's actual backend environment and share the complete output. Browser-level authentication, production PostgreSQL audit persistence, and frontend build remain separate integration checks.

No Docker configuration or database migration is included.

## Agreement Management implementation (2026-12-19)

Added an initial integrated Agreement Management backend module:
- Versioned agreement templates; a new template version deactivates the prior version.
- Unique IOFT agreement IDs and immutable content snapshots at creation.
- Optional institution and collaboration references.
- Draft -> pending acceptance -> accepted/rejected lifecycle endpoints.
- Acceptance captures representative name/email, method, timestamp, evidence reference and SHA-256 hash of the exact accepted content.
- Event history records creation, submission, acceptance and rejection.
- Acceptance/event foreign keys use RESTRICT to preserve legal history.
- Added ORM registration, central API router registration and Alembic migration `agr00120261219`.

API prefix: `/api/v1/agreements`.

Important implementation boundary: the current acceptance endpoint records authenticated internal acceptance evidence. It does not itself constitute a legally qualified electronic signature. External representative identity verification, role/record-scope authorization, approval workflows, renewal automation, document attachment integration and frontend UI remain follow-on implementation items. Do not apply the migration until the full implementation and final test stage are approved.

## Agreement Management frontend (2026-12-19)
- Added an Agreements workspace with searchable/filterable agreement register and summary cards.
- Added template creation, template selection, draft creation, submit/reject actions, acceptance evidence capture, and activity history view.
- Added role-gated `/agreements` route and role-filtered sidebar navigation.
- Acceptance UI requires representative details and explicit confirmation of the displayed agreement version. It clearly states that CRM evidence capture is not itself a qualified electronic signature.
- Frontend implementation is not yet build-tested; authorization and record-scope enforcement must be completed server-side before production use.

## Agreement Management — expiry, renewal and reporting milestone (19 Dec 2026)
- Added a daily agreement expiry processor and integrated its background task into FastAPI startup/shutdown.
- Agreements within 30 days of expiry generate deduplicated in-app reminders for the agreement creator and assigned institution employee.
- Expired agreements transition to `EXPIRED` and receive an immutable activity event.
- Added manager-only renewal initiation, which preserves the prior agreement and creates a linked renewal draft with a new unique agreement ID.
- Added manager-only termination with an activity event.
- Added a manager-only agreement status/expiry summary endpoint and surfaced renewal/termination actions in the Agreements UI.
- No migration was required for this milestone. Scheduler and endpoints have not yet been runtime-tested; tests remain deferred until implementation is complete.
