# Day 3 – Document Metadata Export Security (v21)

Added HTTP-level regression tests for `GET /documents/export/metadata.csv`.

The tests verify that the route delegates document visibility to `service.list_documents`, passes through caller-selected filters, writes an export audit event, neutralizes spreadsheet formula prefixes in user-controlled text, and does not expose the internal storage key. Response cache and content-sniffing protections are also checked.

These are route-contract tests with the visibility service mocked. They do not replace database-backed authorization tests for document list/download/version operations. Those remain a required verification item.

Tests are added but not executed in this package.
