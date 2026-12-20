# IOFT CRM Lead CSV Import — Multipart Request Fix

## Root cause
The shared Axios client defaults requests to `Content-Type: application/json`. The Lead CSV import sends a `FormData` upload, but the request did not explicitly set multipart content type. FastAPI therefore received no `file` form field and returned HTTP 422 (`body.file` missing).

## Files
Replace only:
`frontend/src/components/leads/LeadImportPanel.tsx`

## Changes
- Sets `Content-Type: multipart/form-data` on both preview and confirm upload requests so the browser/Axios can transmit the CSV form field.
- Displays FastAPI validation-array details rather than hiding them behind a generic message.
- Leaves endpoints, CSV fields, role rules, validation, duplicate detection, and import behavior unchanged.

## Install
Copy the file from this package to the matching path in your project, replacing the existing file. No backend change or database migration is required. Restart the Vite dev server or allow HMR to reload, then retry Preview CSV.

Do not confirm the import until the preview has been reviewed.

## Verification
This patch was not run through a frontend build or authenticated browser/API test in this release. Verify by checking the Network request's Request Headers (`Content-Type: multipart/form-data; boundary=...`) and the preview response.
