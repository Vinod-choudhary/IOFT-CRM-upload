# IOFT CRM — Document Management SRS / Phase Coverage Matrix

Basis: uploaded IOFT CRM SRS (17 Dec 2026), Sections 16, 18 and 20; user's Phase 5, Phase 6, Phase 7 and four-day plan. This is a source/package review, not a runtime certification.

Status key: **Included** = corresponding code is present in the supplied patch set; **Partial / verify** = only part of the SRS requirement is represented or live behavior is not established; **Not evidenced** = no sufficient implementation evidence in this bundle. User manually confirmed basic document upload, download, preview and archive working. No additional tests were run for this bundle.

## SRS Section 18 — Document and File Management

| SRS requirement | Evidence in bundle | Status / remaining work |
|---|---|---|
| 18.1 Central repository linked to institutions, contacts, trainers, leads/follow-ups, partnerships, engagements, programs/batches, agreements and operations | Central document model/API and contextual record panel; module association enum and frontend panels | **Partial / verify** — confirm every listed record type and agreement/acceptance model exists; do not invent missing CRM entities. |
| 18.2 Configurable categories | Document category field and UI filters | **Partial** — configurable administration/catalog behavior needs confirmation. |
| 18.3 Upload metadata, uploader/time, multiple docs per record | Upload endpoint, metadata model and frontend | **Included in patch; basic upload manually confirmed**. |
| 18.4 Central library and record-level access | Documents page and RecordDocumentsPanel | **Included / verify** role scopes against real ownership relationships. |
| 18.5 Search and filters | Library filters/search | **Included / verify** filter correctness and scope enforcement. |
| 18.6 Preview/download | Private download and preview endpoints plus frontend modal | **Basic preview/download manually confirmed**; validate supported Office formats separately. |
| 18.7 Version history and accepted agreement evidence | Version model, migration and UI | **Partial / verify** immutable preservation and agreement acceptance evidence. |
| 18.8 Role/record-level access and sensitive-document restrictions | Authorization service and security correction revision | **Partial / verify** — role-by-role and regional/assigned-record scopes are not fully certified. |
| 18.9 Lifecycle states (Active, Archived, Expired, Pending Verification, Verified, Rejected, Superseded) | Status field, expiry metadata, review workflow supplemental revision | **Partial** — latest lifecycle and import-preview revisions both replace the same routes/schemas/service files; reconcile before applying as a single code revision. |
| 18.10 Expiry dates and reminders | Expiry migration, notification scheduler/service and dashboard components | **Included / verify** scheduler operation and reminder deduplication. |
| 18.11 Secure centralized storage outside DB | Private storage service and metadata-only DB model | **Included / verify** filesystem permissions, backup and malware scanning integration. |
| 18.12 File validation, safe names, size/type restrictions | Upload validation in document service | **Partial / verify** content-signature validation, size limits and malware scanning availability. |
| 18.13 Archive/delete safeguards and audit | Archive/status operations and audit integration | **Partial** — permanent deletion safeguards and retention policy need final policy confirmation. |
| 18.14 Audit of upload/view/download/update/archive/delete/access changes | Audit routes and document event logging | **Partial / verify** event coverage for every operation, especially view/denied access and permission changes. |
| 18.15 Document import/export and association validation | Metadata CSV export and import-preview supplemental revision | **Partial** — preview validates metadata only; file bytes are not imported from CSV and must be uploaded securely. |
| 18.16 Activity history | Audit pages and event records | **Partial / verify** complete per-document timeline and audit immutability. |

## SRS Section 16 — Import and Export

| Requirement | Evidence | Status / remaining work |
|---|---|---|
| Excel/CSV sources, sheet selection and flexible column mapping | Document-specific CSV metadata preview only | **Not evidenced for full SRS-wide import**; XLSX/sheet mapping and general CRM import pipeline remain Phase 6 scope. |
| Preview, required fields, types, references, duplicates and row errors | Document metadata preview supplemental revision | **Partial** — document metadata CSV only; no general module importer demonstrated. |
| Confirmed execution, import history, recovery and downloadable row errors | No complete evidence in document patch set | **Not evidenced / Phase 6 gap**. |
| Filtered exports, field selection, role permissions and export audit | Document metadata CSV export | **Partial** — metadata export only; SRS-wide module exports remain separate Phase 6 work. |

## SRS Section 20 — Data Governance and Audit

| Requirement | Evidence | Status / remaining work |
|---|---|---|
| Record ownership, data quality and duplicate controls | Existing CRM ownership and validation services; document association checks | **Partial** — data-quality dashboard and cross-module governance not certified by this document patch. |
| Historical traceability and important modifications | Existing audit module plus document audit integration | **Partial / verify** event completeness and actor/record attribution. |
| Restrict unauthorized data changes and retention/archive | Existing RBAC, document authorization and lifecycle workflow | **Partial / verify** server-side scopes and retention policy. |

## Phase mapping

- **Phase 5:** collaboration/training record integrations and contextual document panels. Verify associations against existing School Partnership, College Engagement, Program, Batch and Session models.
- **Phase 6:** document metadata import/export additions are only a subset; general Excel/CSV import pipeline, report catalog and analytics remain independently required.
- **Phase 7:** security/RBAC, audit, upload validation, lifecycle, backup/restore, integration and final acceptance testing. Testing is intentionally deferred per user instruction.

## Critical integration note

The Import Preview and Lifecycle Review supplemental revisions each replace the same three backend files (`documents/routes.py`, `documents/schemas.py`, `documents/service.py`). They are preserved separately in this bundle and **must not be copied over one another wholesale**. Their changes need a deliberate source-level merge to retain both `/import/preview` and `/review` endpoints. The base consolidated patch remains the base revision; supplemental copies are review inputs, not sequential overwrite instructions.
