"""HTTP regression tests for safe document metadata export responses."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.dependencies import get_current_user, get_db
from app.modules.documents.routes import router as documents_router


class DocumentExportHttpSecurityTests(unittest.TestCase):
    def setUp(self):
        self.user = SimpleNamespace(
            id=77, role=SimpleNamespace(name="EMPLOYEE")
        )
        self.app = FastAPI()
        self.app.include_router(documents_router)
        self.app.dependency_overrides[get_current_user] = lambda: self.user
        self.app.dependency_overrides[get_db] = lambda: None
        self.client = TestClient(self.app)
        self.document = SimpleNamespace(
            id=12, document_name="=HYPERLINK(\"https://bad.test\")",
            category="AGREEMENT", description="+SUM(1,1)",
            related_module="INSTITUTION", related_record_id=5,
            original_filename="@cmd.pdf", file_size=1024,
            mime_type="application/pdf", status="ACTIVE",
            expiry_date=None, uploaded_by_id=77, uploaded_at=None,
            archived_at=None, storage_key="private/secret-storage-key.pdf",
        )

    def tearDown(self):
        self.client.close()
        self.app.dependency_overrides.clear()

    @patch("app.modules.audit.service.audit_service.create_log")
    @patch("app.modules.documents.service.list_documents")
    def test_export_uses_only_service_visible_documents_and_neutralizes_formulas(
        self, list_documents, create_log
    ):
        list_documents.return_value = [self.document]
        response = self.client.get("/documents/export/metadata.csv")

        self.assertEqual(200, response.status_code, response.text)
        self.assertIn("private, no-store", response.headers.get("cache-control", ""))
        self.assertIn("nosniff", response.headers.get("x-content-type-options", ""))
        self.assertIn("'=HYPERLINK", response.text)
        self.assertIn("'+SUM", response.text)
        self.assertIn("'@cmd.pdf", response.text)
        self.assertNotIn("private/secret-storage-key", response.text)
        list_documents.assert_called_once()
        create_log.assert_called_once()

    @patch("app.modules.audit.service.audit_service.create_log")
    @patch("app.modules.documents.service.list_documents")
    def test_export_respects_requested_filters_when_delegating_visibility(
        self, list_documents, create_log
    ):
        list_documents.return_value = []
        response = self.client.get(
            "/documents/export/metadata.csv",
            params={
                "related_module": "INSTITUTION",
                "related_record_id": 5,
                "category": "AGREEMENT",
                "status": "ACTIVE",
            },
        )
        self.assertEqual(200, response.status_code, response.text)
        kwargs = list_documents.call_args.kwargs
        self.assertEqual("INSTITUTION", kwargs["module"])
        self.assertEqual(5, kwargs["record_id"])
        self.assertEqual("AGREEMENT", kwargs["category"])
        self.assertEqual("ACTIVE", kwargs["status"])
        create_log.assert_called_once()


if __name__ == "__main__":
    unittest.main()
