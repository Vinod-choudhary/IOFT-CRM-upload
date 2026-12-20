"""HTTP regression checks for denied access across core CRM modules.

Institutional Coordinators have read access to collaborations and training.
Their data access is restricted by institution assignment in the respective
services.

This test verifies that they cannot access modules whose routes do not grant
them permission.
"""

import unittest
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.dependencies import get_current_user, get_db
from app.modules.collaborations.routes import router as collaborations_router
from app.modules.documents.routes import router as documents_router
from app.modules.institutions.routes import router as institutions_router
from app.modules.leads.routes import router as leads_router
from app.modules.reports.routes import router as reports_router
from app.modules.training.routes import router as training_router


class CoreModuleHttpRbacMatrixTests(unittest.TestCase):
    def setUp(self):
        self.current_user = SimpleNamespace(
            id=901,
            role=SimpleNamespace(name="INSTITUTIONAL_COORDINATOR"),
        )

        self.app = FastAPI()

        for router in (
            institutions_router,
            leads_router,
            collaborations_router,
            training_router,
            documents_router,
            reports_router,
        ):
            self.app.include_router(router)

        self.app.dependency_overrides[get_current_user] = self._user_override
        self.app.dependency_overrides[get_db] = self._db_override

        self.client = TestClient(self.app)

    def _user_override(self):
        return self.current_user

    def _db_override(self):
        # Denied routes should reject the request before accessing the DB.
        return None

    def tearDown(self):
        self.client.close()
        self.app.dependency_overrides.clear()

    def test_institutional_coordinator_is_denied_from_restricted_modules(self):
        endpoints = (
            ("institutions", "/institutions/"),
            ("leads", "/leads/"),
            ("documents", "/documents/"),
            ("reports", "/reports/available"),
        )

        for module, path in endpoints:
            with self.subTest(module=module, path=path):
                response = self.client.get(path)

                self.assertEqual(
                    403,
                    response.status_code,
                    f"{module} should deny Institutional Coordinator access. "
                    f"Received {response.status_code}: {response.text}",
                )


if __name__ == "__main__":
    unittest.main()