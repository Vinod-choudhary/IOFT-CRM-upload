# Day 3 RBAC Security Hardening – v20

## Scope of this update

This update addresses Employee lead ownership escalation paths and records the document/report access paths reviewed in the current source baseline.

## Lead security changes

- Employee lead creation now requires an existing institution assigned to the authenticated Employee.
- Employee-created leads are automatically assigned to that Employee; an Employee cannot create a lead assigned to another user.
- Employees cannot change a lead's institution, institution name, or assigned employee during update.
- Lead reassignment is limited to ADMIN, MANAGEMENT, and REGIONAL_MANAGER at both the route and service layers.
- Employee assignable-user lookup returns only the authenticated Employee. Regional Manager lookup remains limited to employee IDs associated with scoped leads.
- Regional Manager lead reads continue to resolve the linked institution and enforce geographic scope on direct-ID access.

## Document access review

The document metadata export uses `service.list_documents`, so it inherits the same per-record filtering as the document library. Download, preview, version-history, version-download, version-preview, expiry and review operations resolve the parent document and invoke `_require_existing_document_access` before returning or mutating protected content. These paths are source-reviewed; no new document endpoint tests were executed in this update.

## Report access review

Detailed report queries apply role-specific filters:

- Regional Manager: institutions, leads, training programs, batches, sessions, assignments, collaborations and institution-linked follow-ups are scoped through geographically scoped institutions.
- Employee: leads and follow-ups are restricted to assigned records; activity records are restricted to the current actor.
- Trainer: training reports are restricted to the trainer's own assignments; activities are restricted to the current actor.
- Trainer records for Regional Managers fail closed because the Trainer model does not carry the geographic fields required by the shared geographic scope helper.

Report paths still require endpoint-level regression tests, especially export routes and edge cases involving assignments without a program/batch relationship.

## Regression tests added

`backend/tests/test_module_record_scope_services.py` now includes tests for:

1. Employee cannot relink an assigned lead to an institution outside their assignment.
2. Employee cannot reassign a lead to another employee.
3. Regional Manager cannot directly retrieve a lead linked to an out-of-scope institution.

Tests are added but not executed in this package.

## Verification state

- Source changes: completed for the items above.
- ZIP integrity: checked during packaging.
- Python test execution: pending.
- Full backend suite: pending.
- Frontend production build: pending.
- Database migration: not required by these changes.
