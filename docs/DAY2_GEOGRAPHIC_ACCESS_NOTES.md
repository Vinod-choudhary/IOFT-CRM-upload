# Day 2 – Regional Manager Geographic Access

## Implemented
- Added `user_geographic_scopes` with support for multiple location scopes per user.
- Added Admin-only list, create and delete endpoints for assigning scopes to Regional Managers.
- Added fail-closed scope filtering for institution list and detail operations.
- Enforced scope on institution create/update so a Regional Manager cannot create a record outside or move a record outside their assigned geography.
- Added Regional Manager lead access, with linked-institution scope checks on list, detail, create and update.
- Restricted Regional Manager assignable-user lookup to employees already assigned to leads in the manager's permitted geography.
- Added Regional Manager navigation access to Institutions and Leads.

## Security behavior
- No configured scope means no geographic records are visible.
- A scope matches only when every non-empty field on the scope matches the institution location (case-insensitive).
- Multiple scopes are combined with OR.
- Regional Manager leads without an institution link are hidden and cannot be created/updated by that role.
- Backend checks are authoritative; hiding frontend navigation is not used as the security boundary.

## Remaining SRS work
- Configurable named operational-region catalogue and assignment history.
- Geographic restrictions for dashboard/report aggregates, trainer availability, collaborations, agreements, training programs and other related modules.
- Admin UI for managing scopes.
- End-to-end permission tests with two Regional Managers assigned to disjoint regions.

## Migration
- Revision: `b26e9a4d7c31`
- Down revision: `a17d5e8c4b20`

## Admin scope-management interface (follow-on)
- Added a Regions action to each Regional Manager row in User Management.
- The modal loads existing scopes, supports adding country/state/district/city scopes, and removes individual scopes after confirmation.
- The UI explicitly warns when a Regional Manager has no assigned scope; backend fail-closed behavior remains authoritative.
- The API remains Admin-only and accepts multiple independent scopes.

## Remaining work after this follow-on
- Geographical scoping has not yet been extended to collaboration, agreement, training, trainer-availability, dashboard or report queries. Do not treat this UI addition as completion of all SRS geographical access requirements.
- The current schema supports hierarchical country/state/district/city values, not a separate named operational-region catalogue or historical assignment records.
- Frontend production build and live browser verification were not run in this environment because frontend dependencies are not installed in the extracted release workspace.

## Collaboration geographical enforcement (v5)

Regional Manager access is now included in collaboration read/write role gates. School partnership and college engagement list queries join their parent institution and apply the assigned geographical scopes. Detail reads, academic-year reads, edits, status changes, and active-status changes resolve the collaboration through the same scoped institution join. Creation and institution reassignment validate the target institution against the manager's assigned country/state/district/city scopes. Out-of-scope records return the same not-found response used for inaccessible collaboration details.

This change covers school partnerships, school partnership academic-year records, and college engagements. It does not yet claim geographical enforcement for trainer availability, dashboards, reports, or every training subresource.
