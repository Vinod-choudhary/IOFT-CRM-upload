"""Regression tests for centralized CSV/XLSX/PDF report exports.

Run from the backend directory with:
    .\\.venv\\Scripts\\python.exe -m unittest tests.test_report_export_security
"""
from __future__ import annotations

import io
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from openpyxl import load_workbook

from app.modules.reports import export_service


class ReportExportSecurityTests(unittest.TestCase):
    def setUp(self):
        self.db = object()
        self.user = SimpleNamespace(id=42)
        self.records = [
            {
                "id": 1,
                "lead_name": "Normal Lead",
                "email": "normal@example.test",
                "notes": '=HYPERLINK("https://example.test")',
            },
            {
                "id": 2,
                "lead_name": "Second Lead",
                "email": "second@example.test",
                "notes": "@SUM(1,1)",
            },
        ]

    def _report_result(self, skip=0, limit=500):
        rows = self.records[skip:skip + limit]
        return {"records": rows, "total": len(self.records)}

    @patch("app.modules.reports.export_service.audit_service.create_log")
    @patch("app.modules.reports.export_service.report_service.get_detailed_report")
    @patch("app.modules.reports.export_service.report_service.check_report_access")
    def test_csv_export_neutralizes_formula_cells_and_audits_success(
        self, check_access, get_report, create_log
    ):
        get_report.side_effect = lambda **kwargs: self._report_result(
            kwargs["skip"], kwargs["limit"]
        )
        content, filename, media_type, count = export_service.build_report_export(
            self.db, self.user, report_type="leads", export_format="csv"
        )
        text = content.decode("utf-8-sig")
        self.assertEqual(2, count)
        self.assertTrue(filename.endswith(".csv"))
        self.assertIn("text/csv", media_type)
        self.assertIn("'=HYPERLINK", text)
        self.assertIn("'@SUM", text)
        check_access.assert_called_once_with(self.user, "leads")
        create_log.assert_called_once()
        audit = create_log.call_args.kwargs
        self.assertEqual("REPORT_EXPORT", audit["action"])
        self.assertEqual("csv", audit["new_values"]["export_format"])
        self.assertEqual(2, audit["new_values"]["record_count"])
        self.assertEqual("SUCCESS", audit["new_values"]["status"])

    @patch("app.modules.reports.export_service.audit_service.create_log")
    @patch("app.modules.reports.export_service.report_service.get_detailed_report")
    @patch("app.modules.reports.export_service.report_service.check_report_access")
    def test_xlsx_export_is_a_valid_workbook_and_neutralizes_formulas(
        self, check_access, get_report, create_log
    ):
        get_report.side_effect = lambda **kwargs: self._report_result(
            kwargs["skip"], kwargs["limit"]
        )
        content, filename, media_type, count = export_service.build_report_export(
            self.db, self.user, report_type="leads", export_format="xlsx"
        )
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        sheet = workbook.active
        values = list(sheet.values)
        workbook.close()
        self.assertEqual(2, count)
        self.assertTrue(filename.endswith(".xlsx"))
        self.assertEqual(export_service.XLSX_MEDIA_TYPE, media_type)
        self.assertEqual("id", values[0][0])
        self.assertEqual("'=HYPERLINK(\"https://example.test\")", values[1][3])
        self.assertEqual("xlsx", create_log.call_args.kwargs["new_values"]["export_format"])

    @patch("app.modules.reports.export_service.audit_service.create_log")
    @patch("app.modules.reports.export_service.report_service.get_detailed_report")
    @patch("app.modules.reports.export_service.report_service.check_report_access")
    def test_pdf_export_has_pdf_signature_and_audits_success(
        self, check_access, get_report, create_log
    ):
        get_report.side_effect = lambda **kwargs: self._report_result(
            kwargs["skip"], kwargs["limit"]
        )
        content, filename, media_type, count = export_service.build_report_export(
            self.db, self.user, report_type="leads", export_format="pdf"
        )
        self.assertTrue(content.startswith(b"%PDF-"))
        self.assertTrue(filename.endswith(".pdf"))
        self.assertEqual("application/pdf", media_type)
        self.assertEqual(2, count)
        self.assertEqual("pdf", create_log.call_args.kwargs["new_values"]["export_format"])

    @patch("app.modules.reports.export_service.audit_service.create_log")
    @patch("app.modules.reports.export_service.report_service.get_detailed_report")
    @patch("app.modules.reports.export_service.report_service.check_report_access")
    def test_page_scope_preserves_pagination_and_filters(
        self, check_access, get_report, create_log
    ):
        get_report.return_value = {"records": [self.records[1]], "total": 2}
        export_service.build_report_export(
            self.db,
            self.user,
            report_type="leads",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            status="NEW",
            export_format="csv",
            scope="page",
            skip=1,
            limit=1,
        )
        kwargs = get_report.call_args.kwargs
        self.assertEqual(1, kwargs["skip"])
        self.assertEqual(1, kwargs["limit"])
        self.assertEqual("NEW", kwargs["status"])
        self.assertEqual(date(2026, 1, 1), kwargs["start_date"])
        self.assertEqual(1, create_log.call_args.kwargs["new_values"]["record_count"])

    @patch("app.modules.reports.export_service.audit_service.create_log")
    @patch("app.modules.reports.export_service.report_service.get_detailed_report")
    @patch("app.modules.reports.export_service.report_service.check_report_access")
    def test_denied_report_access_does_not_export_or_audit(
        self, check_access, get_report, create_log
    ):
        check_access.side_effect = HTTPException(status_code=403, detail="Forbidden")
        with self.assertRaises(HTTPException) as raised:
            export_service.build_report_export(
                self.db, self.user, report_type="trainers", export_format="csv"
            )
        self.assertEqual(403, raised.exception.status_code)
        get_report.assert_not_called()
        create_log.assert_not_called()

    @patch("app.modules.reports.export_service.audit_service.create_log")
    @patch("app.modules.reports.export_service.report_service.check_report_access")
    def test_invalid_format_is_rejected_without_audit(self, check_access, create_log):
        with self.assertRaises(HTTPException) as raised:
            export_service.build_report_export(
                self.db, self.user, report_type="leads", export_format="xls"
            )
        self.assertEqual(422, raised.exception.status_code)
        check_access.assert_not_called()
        create_log.assert_not_called()

    @patch("app.modules.reports.export_service.MAX_EXPORT_RECORDS", 2)
    @patch("app.modules.reports.export_service.EXPORT_PAGE_SIZE", 2)
    @patch("app.modules.reports.export_service.report_service.get_detailed_report")
    def test_all_scope_rejects_exports_over_safety_limit(self, get_report):
        get_report.side_effect = [
            {"records": [{"id": 1}, {"id": 2}], "total": 3},
            {"records": [{"id": 3}], "total": 3},
        ]
        with self.assertRaises(HTTPException) as raised:
            export_service._collect_records(
                self.db,
                self.user,
                report_type="leads",
                start_date=None,
                end_date=None,
                status=None,
                scope="all",
                skip=0,
                limit=100,
            )
        self.assertEqual(413, raised.exception.status_code)


if __name__ == "__main__":
    unittest.main()
