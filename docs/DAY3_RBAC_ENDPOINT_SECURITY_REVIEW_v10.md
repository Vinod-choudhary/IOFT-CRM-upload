# IOFT CRM – Day 3 Endpoint Security Review (v10)

**Purpose:** Consolidate the next endpoint-level review after the v9 role matrix. This is a source-inspection report, not runtime certification.

## 1. Newly reviewed endpoint groups

| Endpoint group | Authentication / role gate | Record-level control observed | Result |
|---|---|---|---|
| Audit logs | `ADMIN`, `MANAGEMENT` | No Regional Manager/Employee access | Restricted; consistent with current route policy |
| Notifications | `ADMIN`, `MANAGEMENT`, `EMPLOYEE`, `TRAINER_COORDINATOR`, `TRAINER` | Service operations are keyed to the authenticated user's ID | Per-user isolation exists; Regional Manager and Institutional Coordinator are omitted from the role allowlist |
| Documents | Authenticated user at router; role and record checks in service | Role allowlists plus linked-record checks; Regional Manager uses linked Institution geographic scope | Strong layered service checks observed; keep service checks mandatory |
| Institution contacts | `ADMIN`, `MANAGEMENT`, `EMPLOYEE`, `TRAINER_COORDINATOR` | Contact service resolves institution/contact IDs, but the inspected list/get helpers do not receive the current user or enforce assignment/geographic scope | **HIGH PRIORITY: cross-institution record access risk** |
| Trainer identity | Trainer self-service plus Admin/Management/Trainer Coordinator review roles | Ownership helper verifies trainer profile and request ownership | Ownership control observed; runtime isolation tests pending |
| Profile photos | Self-service routes plus restricted admin/trainer operations | Service-level user/trainer profile checks | Source review only; test cross-user reads and writes |
| Training | Role constants plus service-level trainer and geographic scopes | Program/batch/session/assignment lookups are scoped through related records | Source review only; nested-record bypass tests pending |
| Collaborations | Read and write role constants | Service-level linked institution/geographic checks | Source review only; academic-year parent lookup tests pending |
| Follow-ups | Read/write role constants include Regional Manager | Service-level institution/lead scope | Source review only; unlinked-lead edge case tests pending |
| User administration | Admin-only geographic-scope management; user CRUD has endpoint-specific role dependencies | Endpoint-specific | Inspect each handler and test privilege boundaries before sign-off |

## 2. High-priority finding – Institution Contacts

`backend/app/modules/institutions/contact_routes.py` applies a shared role allowlist to contact list/detail/create/update/archive/restore operations. The service helpers inspected in `contact_service.py` resolve an institution by ID and query contacts by institution ID, but do not accept `current_user` and do not call `ensure_geographic_access` or an employee-assignment check.

Impact: an otherwise permitted user may be able to request contacts by changing `institution_id` in the URL, even if that institution is outside their assigned records/region. The route allowlist itself does not provide record-level isolation.

Required remediation before release:
1. Introduce a single authorization helper that checks the parent Institution for the caller before every contact operation.
2. For `REGIONAL_MANAGER`, use the shared `ensure_geographic_access(db, Institution, institution, user)` policy.
3. For `EMPLOYEE`, enforce the existing institution assignment rule (`assigned_employee_id == user.id`) unless the approved SRS specifies another relationship.
4. Keep Admin/Management organization-wide. Keep Trainer Coordinator access only if the SRS and operational policy approve it; do not assume their role implies institution-wide contact access.
5. Add direct API tests for list, detail, create, update, archive and restore across two institutions and two geographic scopes.

No code change was made in this pass because the correct Trainer Coordinator institution-contact scope must be grounded in the approved SRS and the helper must be applied consistently to all handlers.

## 3. Notifications role gap

The notification router omits `REGIONAL_MANAGER` and `INSTITUTIONAL_COORDINATOR`, while notification service methods operate on the authenticated user's own ID. The current source supports a safe per-user pattern, but enabling omitted roles should be done as an explicit policy decision and followed by endpoint tests. No permission expansion was made in this pass.

## 4. Document service checks confirmed

- Listing filters the result set by `_record_access` for each related CRM record.
- Upload, status, version, expiry, download and preview operations perform role checks and/or related-record authorization in the service layer.
- Trainer document access is limited to the trainer's own linked profile/assigned training context; Trainer write access is denied.
- Regional Manager institution-linked document access resolves through the linked Institution geographic scope.
- Institutional Coordinator remains excluded from the document service role sets.
- The router's `get_current_user` dependency is not the only protection; service authorization is essential and must not be removed.

## 5. Remaining high-value verification cases

- Institution contacts: cross-institution and cross-region isolation for every operation (highest priority).
- Notifications: verify user A cannot read/update/delete user B notifications by changing IDs.
- Documents: cross-record IDOR tests for all document/version endpoints and CSV export.
- Profile photos: cross-user and cross-trainer IDOR tests.
- Training: trainer A cannot inspect trainer B's assignment, session attendance or documents.
- Collaborations: Regional Manager cannot access a partnership/academic year through an unscoped child ID.
- Reports/search: ensure exported/search result sets apply the same scope as list/detail APIs.
- Users/geographic scopes: only Admin can create, alter or delete user geographic assignments.

## 6. Execution status

- Source inspection performed for the endpoint groups above.
- No code changes or database migrations in this pass.
- No runtime API tests, full backend suite, or frontend production build executed.
- Do not mark this audit as release sign-off until the contact authorization finding is fixed and the role-isolation suite is run.
