# IOFT CRM Requirements Completion Matrix

## Scope and evidence

This is a provisional audit of the accessible Phase 1 brief and the Phase 2 /
Phase 3 requirements supplied in the conversation, compared with the current
repository implementation. The linked 305-page SRS was not available as
searchable text in this environment, so this is not a verified line-by-line
SRS crosswalk. No requirement is marked complete solely because a frontend
page exists: backend routes, services, models, permissions, and persistence
relationships were reviewed where accessible.

The weighted estimate assigns 30% to Phase 1, 30% to Phase 2, and 40% to Phase
3. Within each phase, the listed rows are equally weighted. Complete = 1,
partial = 0.5, and missing = 0. These are implementation estimates, not test
coverage or an SRS acceptance sign-off.

## Phase 1 — Project foundation (30%)

| Requirement | Status | Evidence / remaining work |
|---|---|---|
| Organized frontend, backend, database and API structure | Complete | React/Vite frontend, FastAPI modules, SQLAlchemy models and Alembic migrations are present. |
| Core MVP entities and relationships | Partial | Institution/contact, lead/follow-up, trainer, program/batch/session/assignment, and collaboration models exist. Database migration execution and live PostgreSQL relationships were not verified in this environment. |
| Authentication, logout, protected routes and server-side RBAC | Complete | JWT authentication and backend role dependencies are implemented; frontend route/control visibility is supplementary. |
| Reusable navigation, page title, breadcrumbs, notifications and profile | Partial | Main navigation/profile controls exist; notifications remain a placeholder. |
| Permission-aware global CRM search | Partial | Authenticated `GET /api/v1/search/` and the responsive, debounced, keyboard-accessible Topbar UI are implemented with categorized, bounded results, archive filtering, role scopes, and record-detail deep links. Runtime route import, authenticated API/data-scope behavior, and browser navigation remain unverified because sandbox package access was denied and no live database/API request was performed. |
| Professional responsive application design | Partial | Shared light-theme layouts and responsive page structures exist; visual/browser validation was not performed. |
| Dashboard KPIs, recent activity and upcoming follow-ups from backend data | Complete | Dashboard calls role-scoped APIs for current data; no sample business records were introduced. Live database results remain unverified. |
| Modular APIs, request validation, error responses and logging | Complete | FastAPI routers, Pydantic schemas, module services, global error handling and logging are present. |
| Startup, PostgreSQL, migrations, login and role verification | Partial | Backend imports and router registration succeeded with the project virtual environment. Requirements parse successfully. PostgreSQL connectivity and migration execution could not be verified; no database records were changed. |
| Local setup documentation and environment template | Complete | Root README documents setup; backend and frontend notes now point to the canonical guide. API URL and CORS origins are configurable. |
| Git repository and committed deliverable | Partial | The repository exists, but this workspace has pre-existing uncommitted changes; they were preserved and not committed. |

**Provisional Phase 1 score: 72.7%.**

## Phase 2 — Institutions and contacts (30%)

| Requirement | Status | Evidence / remaining work |
|---|---|---|
| Institution create/read/update, category and status management | Complete | Institution service and routes cover school/college records and category-specific details. |
| Institution search, filtering and pagination | Complete | Listing supports validated pagination and search/filter parameters. |
| One institution to multiple contacts | Complete | Contacts are separate institution-linked records with contact details and primary-contact handling. |
| Contact create/read/update and archive preservation | Complete | Contact routes/services support non-destructive archiving and archived-record filtering. |
| Duplicate detection and relationship integrity | Partial | Duplicate checks and relationship validation exist; policy edge cases and database constraints were not exercised against PostgreSQL. |
| Server-side permissions | Complete | Read/write role gates are present on institution and contact APIs. |
| Institution/contact links to leads, follow-ups and collaborations | Complete | Lead conversion and follow-up validation use institution/contact relationships; collaboration records link to institutions. |
| Auditability and historical record handling | Partial | Audit events exist for key workflows and records are retained through archiving; coverage of every edit/status action is not proven. |

**Provisional Phase 2 score: 87.5%.**

## Phase 3 — Leads and operational modules (40%)

| Requirement | Status | Evidence / remaining work |
|---|---|---|
| Lead create/edit, assignment and status transitions | Complete | Lead APIs/services and frontend flows are present, including role-scoped access and assignment. |
| Lead details: overview, contact, follow-up history and activity | Complete | Details view consumes lead/follow-up data and audit activity APIs; no dummy timeline records are used. |
| Follow-up creation, history, assignment and validation | Complete | Follow-up service validates lead/institution/contact ownership, dates, status and assigned-user eligibility. |
| Pipeline stages and transition coverage | Partial | Status transitions are constrained and implemented, but exact SRS stage names and lifecycle are unavailable for comparison. |
| Lead conversion to institution/collaboration | Complete | Conversion is handled as a transaction and creates/links the category-specific collaboration while preserving lead linkage and audit history. |
| Trainer profiles, skills, availability, experience, status and details | Complete | Trainer profile, skill, technical-domain, availability, qualification/certification, document, lifecycle, linked-user, assignment-history and activity services are present with database-backed frontend workflows. |
| Trainer availability enforced by assignments | Complete | Assignment validation now checks scheduled/ongoing batch sessions against configured weekly availability, including unavailable windows. Unconfigured availability remains non-blocking for compatibility. |
| Training programs, batches, sessions and assignments | Complete | CRUD/status flows and relationship/date/conflict validation exist. PostgreSQL execution was not verified. |
| School partnerships, college engagements and academic-year lifecycle | Complete | Collaboration modules support institution links, academic-year filtering and lifecycle/status management. Exact SRS-specific fields remain unverified. |
| Reports and cross-module analytics | Partial | Backend report endpoints and data-backed report views exist; exact SRS report catalog and export acceptance criteria remain unverified. |
| Users, profile and Settings | Partial | User administration, read-only profile and password change exist. No profile-update or preference API was found; do not add one without SRS evidence. |
| Cross-module history, live startup and deployment readiness | Partial | Core links and audit data are present. Local PostgreSQL/service status could not be verified here, and production hosting, TLS, backups and monitoring are not configured in this repository. |

**Provisional Phase 3 score: 83.3%.**

## Weighted estimate

`(Phase 1 72.7% × 30%) + (Phase 2 87.5% × 30%) + (Phase 3 83.3% × 40%) = 81.4%`

**Overall provisional implementation progress: 81%.** The estimate should be
recalculated after a searchable SRS crosswalk, live PostgreSQL verification,
and acceptance testing are available.

## Conflicts, gaps and verification limits

- **Missing / incomplete:** notifications remain a placeholder; production hosting, HTTPS termination,
  backup/restore, monitoring, and a database-aware readiness check are not
  configured in this repository.
- **Conflicting:** no direct requirement conflict could be confirmed from the
  accessible project brief. The PDF/SRS was not searchable, so suspected
  differences in pipeline stages, reports, and account preferences are
  recorded as unverified, not resolved by assumption.
- The full SRS text was not accessible, so pipeline vocabulary, exact report
  requirements, profile/preferences scope, and deployment requirements remain
  unverified rather than being guessed.
- Settings preserves the existing password-change flow. The accessible Phase 1
  brief calls for profile and Settings navigation, but does not require editing
  profile fields or preferences. Those would need an SRS-backed API contract.
- `GET /health` checks the API process only; it does not verify PostgreSQL.
- The configured local database endpoint is `localhost:5432/ioft_crm`. The
  sandbox denied service-manager inspection and prior PostgreSQL access was
  blocked, so database startup/connectivity and migration state remain
  unresolved. No database records were changed.
- Automated frontend/backend test suites were not found or run. Backend
  `compileall`, frontend lint, and the production build passed. A live FastAPI
  import/route-registration check was blocked when the sandbox denied access to
  the installed FastAPI package; database integration and migration execution
  remain unverified.
- Production deployment still needs HTTPS termination, production secrets and
  database configuration, restricted CORS origins, backups/restore, monitoring,
  and a database-aware readiness check.
