# IOFT CRM – Day 3 Role Permission Matrix (v9)

**Scope:** Source-level audit of the current Day 3 RBAC package. This is an implementation matrix, not a claim that every workflow has passed runtime authorization tests.

## Role-level capability matrix

| Module / capability | Admin | Management | Regional Manager | Institutional Coordinator | Employee | Trainer Coordinator | Trainer |
|---|---|---|---|---|---|---|---|
| Dashboard API | Full dashboard | Management dashboard | Geographically scoped | Not enabled | Assigned-lead dashboard | Trainer coordination dashboard | Own training dashboard |
| Reports API | Broad reports incl. users | Operational reports | Geographic reports | Not enabled | Institutions, leads, follow-ups, activities | Institutions, trainers, training, collaborations, activities | Training, batches, sessions, assignments, activities |
| Institutions read | Yes | Yes | Geographic scope | Not enabled | Yes (service row-scope must be respected) | Yes | Yes |
| Institutions create/update | Yes | Yes | Yes, location validated | Not enabled | Yes | No | No |
| Institution status changes | Yes | Yes | No | No | No | No | No |
| Leads read | Yes | Yes | Geographic scope | Not enabled | Assigned leads | Yes | No |
| Leads create/update | Yes | Yes | Geographic scope | No | Yes, assignment rules apply | No | No |
| Collaborations read | Yes | Yes | Geographic scope | Not enabled | Yes | Yes | No |
| Collaborations write | Yes | Yes | Yes, geographic validation | No | No | Yes | No |
| Training read | Yes | Yes | Geographic scope | Not enabled | Yes | Yes | Own assigned records (service scope) |
| Training program/batch/session writes | No direct role write | No direct role write | No direct role write | No | No | Yes | No |
| Trainer directory read | Yes | Yes | Route-level availability differs; directory geography is not fully enforced | No | No | Yes | Own trainer profile APIs |
| Trainer management writes | Yes | Yes | No | No | No | Yes | No |
| Assignment response | No special self-service | No special self-service | No special self-service | No | No | Manage assignments | Own pending assignment accept/reject |
| Attendance | Authorized management roles | Authorized management roles | Read scoped records | No | No | Record attendance | Own assigned session attendance only |
| Documents | Role/record scoped | Role/record scoped | Institution geography scoped | Deliberately excluded pending assignment relation | Role/record scoped | Role/record scoped | Own/authorized trainer docs |
| User administration | Yes | Restricted by endpoint | Restricted by endpoint | No | No | No | No |
| Audit logs | Admin/management role policy | Admin/management role policy | Check endpoint-specific policy | No | No | No | No |

## Confirmed structural gaps / decisions

1. **Institutional Coordinator:** The role is not enabled for dashboard or reports. Institution/contact/document access remains excluded because the current schema does not establish a reliable coordinator-to-institution assignment relation. Do not infer access from the role name.
2. **Regional Manager trainer directory:** `Trainer` has country, state and city but no district. The shared geographic filter fails closed when a scope dimension is absent on the target model. Consequently, a district-specific scope cannot return trainer directory rows. Trainer availability route permissions and directory route permissions are not identical; keep this distinction visible until a proper relationship/scope design is approved.
3. **Dashboard data scope:** Dashboard service has explicit branches for Admin, Management, Regional Manager, Employee, Trainer Coordinator and Trainer. Institutional Coordinator has no branch. Regional Manager institution/lead/collaboration/training/follow-up data is scoped in relevant service paths; verify every nested statistic before production.
4. **Report scope:** Report access map mirrors six supported roles. Regional Manager report services contain geographic filtering paths, but assignment records without a resolvable program/institution link require a separate edge-case test.
5. **Trainer Coordinator:** Can manage training and collaboration workflows per route role constants. Do not interpret broad read permission as authority to administer users or all CRM records.
6. **Employee:** Has institution and lead write permissions and collaboration read permissions. Employee institution statistics are derived from institutions linked to their assigned leads because `Institution` has no direct `assigned_employee_id` field in this package.

## Required verification before sign-off

- Execute endpoint-level 401/403/404 tests for all seven roles, including direct API calls that bypass frontend navigation.
- Seed multiple geographic scopes and verify Regional Manager list, detail, update, report, export, search, document and nested training endpoints cannot cross scope boundaries.
- Test Regional Manager scope combinations against Trainer fields; explicitly test district-only scopes fail closed.
- Test Trainer access to another trainer's assignments, attendance, documents and profile photo; expect denial/not-found.
- Test Employee access to another employee's leads/follow-ups and linked institution records.
- Confirm frontend route guards, sidebar items and action buttons match the backend matrix.
- Resolve Institutional Coordinator's intended data model and SRS scope before enabling any endpoints.
- Run full backend suite and frontend production build only at the final verification stage, per project execution preference.

## Verification status

- Source inspection: performed for dashboard, reports, institutions, leads, collaborations, training, trainer routes, documents, profile photos, search and audit route permission declarations.
- Runtime endpoint authorization suite: **not yet run**.
- Full backend test suite: **not yet run**.
- Frontend production build: **not yet run**.
- Database migration: **not required in this pass**.

## v13 contact-access clarification

Institution contact endpoints now authorize the parent institution on every operation. Admin and Management are organization-wide; Regional Managers are geographically scoped; Employees are restricted to institutions whose `assigned_employee_id` matches their user ID. Trainer Coordinator is excluded from contact endpoints pending an explicit institution-assignment relationship. Focused regression tests have been added but are not yet executed.
