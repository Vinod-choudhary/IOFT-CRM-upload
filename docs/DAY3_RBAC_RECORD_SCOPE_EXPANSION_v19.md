# Day 3 RBAC Record-Scope Expansion — v19

## Purpose

Expand the Regional Manager record-level regression coverage beyond institutions, school partnerships, and training programs. The tests exercise the SQLAlchemy service functions used by the API list/detail handlers.

## Added coverage

The existing `backend/tests/test_module_record_scope_services.py` now includes:

- College Engagement list scoping to institutions in the Regional Manager's assigned geographic scope.
- College Engagement direct-ID lookup denial for an out-of-region institution (404).
- Training Batch list scoping through the parent Training Program and Institution.
- Training Batch direct-ID lookup denial for an out-of-region program (404).
- Training Session list scoping through Batch → Training Program → Institution.
- Training Session direct-ID lookup denial for an out-of-region institution (404).
- Batch and Session queries fail closed when the Regional Manager has no geographic scope.
- Collaboration report results include only in-scope School Partnerships and College Engagements.
- Collaboration report results fail closed when geographic scope is absent.

This expands the service-level test class from 5 to 12 test methods.

## Security implementation observations

- Collaboration detail retrieval uses `_get_scoped_collaboration`, which joins the parent Institution and applies geographic scope.
- College Engagement listing joins Institution and applies geographic scope.
- Training Batch scope derives from scoped Training Programs.
- Training Session scope derives from scoped Batches.
- Collaboration reporting separately scopes both School Partnership and College Engagement query sets through institution IDs.

## Still outstanding

- Execute this test module in the project's supported Python environment.
- Add equivalent HTTP-level positive and negative tests for these new scenarios.
- Lead record-level tests (including unlinked legacy leads and direct-ID requests) need a SQLite-compatible test schema or the project's PostgreSQL test database because the Lead model has a PostgreSQL-specific date check expression.
- Document download/version/preview/export tests need temporary storage and route dependency fixtures.
- Detailed Reports tests are still required for each report category, not only the combined collaborations report.
- Full backend suite and frontend production build remain pending.

## Verification declaration

No tests or frontend build were executed for this package. The ZIP archive is integrity-checked only. No database migration is included or required by these test-only additions.
