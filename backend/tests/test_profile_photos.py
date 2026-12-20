import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.database.session import Base
import app.database.models
from app.modules.audit.models import AuditLog
from app.modules.profile_photos import service
from app.modules.profile_photos.storage import validate_photo
from app.modules.trainers.trainer import Trainer
from app.modules.users.role import Role
from app.modules.users.user import User


def image_bytes(image_format: str) -> bytes:
    output = BytesIO()
    Image.new("RGB", (16, 16), color="blue").save(output, format=image_format)
    return output.getvalue()


class ProfilePhotoTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(
            self.engine,
            tables=[
                Role.__table__,
                User.__table__,
                Trainer.__table__,
                AuditLog.__table__,
            ],
        )
        self.db = sessionmaker(bind=self.engine)()
        self.storage = tempfile.TemporaryDirectory()
        self.storage_patch = patch.object(
            settings,
            "PROFILE_PHOTO_STORAGE_DIR",
            self.storage.name,
        )
        self.storage_patch.start()
        self.roles = {
            name: Role(name=name)
            for name in ("ADMIN", "MANAGEMENT", "EMPLOYEE", "TRAINER")
        }
        self.db.add_all(self.roles.values())
        self.db.flush()
        self.admin = self.make_user("admin", "ADMIN")
        self.manager = self.make_user("manager", "MANAGEMENT")
        self.employee = self.make_user("employee", "EMPLOYEE")
        self.other_employee = self.make_user("other", "EMPLOYEE")
        self.trainer_user = self.make_user("trainer", "TRAINER")
        self.other_trainer_user = self.make_user("other-trainer", "TRAINER")
        self.trainer = self.make_trainer("Trainer", user_id=None)
        self.linked_trainer = self.make_trainer(
            "Linked trainer",
            user_id=self.trainer_user.id,
        )
        self.other_linked_trainer = self.make_trainer(
            "Other linked trainer",
            user_id=self.other_trainer_user.id,
        )
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        self.storage_patch.stop()
        self.storage.cleanup()

    def make_user(self, name: str, role_name: str) -> User:
        user = User(
            full_name=name,
            email=f"{name}@example.test",
            hashed_password="not-a-real-password",
            role=self.roles[role_name],
            is_active=True,
        )
        self.db.add(user)
        self.db.flush()
        return user

    def make_trainer(self, name: str, user_id: int | None) -> Trainer:
        trainer = Trainer(
            trainer_code=f"TRN-{name.replace(' ', '').upper()}",
            full_name=name,
            trainer_type="EXTERNAL",
            experience_years=0,
            is_active=True,
            lifecycle_status="ACTIVE",
            user_id=user_id,
        )
        self.db.add(trainer)
        self.db.flush()
        return trainer

    def test_accepts_valid_jpeg_png_and_webp(self):
        samples = (
            ("portrait.jpg", "image/jpeg", "JPEG"),
            ("portrait.png", "image/png", "PNG"),
            ("portrait.webp", "image/webp", "WEBP"),
        )
        for filename, mime_type, image_format in samples:
            with self.subTest(image_format=image_format):
                extension, result_mime = validate_photo(
                    filename,
                    mime_type,
                    image_bytes(image_format),
                )
                self.assertEqual(Path(filename).suffix, extension)
                self.assertEqual(mime_type, result_mime)

    def test_rejects_bad_signatures_mime_types_and_oversized_images(self):
        with self.assertRaises(HTTPException) as bad_signature:
            validate_photo("portrait.png", "image/png", b"not an image")
        self.assertEqual(422, bad_signature.exception.status_code)

        with self.assertRaises(HTTPException) as wrong_mime:
            validate_photo("portrait.png", "image/jpeg", image_bytes("PNG"))
        self.assertEqual(415, wrong_mime.exception.status_code)

        with patch.object(settings, "PROFILE_PHOTO_MAX_SIZE_MB", 1):
            with self.assertRaises(HTTPException) as oversized:
                validate_photo("portrait.png", "image/png", b"x" * (1024 * 1024 + 1))
        self.assertEqual(413, oversized.exception.status_code)

    def test_upload_and_delete_preserve_metadata_and_clean_private_file(self):
        uploaded = service.upload_own_user_photo(
            self.db,
            self.employee,
            "portrait.png",
            "image/png",
            image_bytes("PNG"),
        )
        self.assertEqual(uploaded["photo_url"], self.employee.photo_url)
        self.assertNotIn(self.employee.photo_storage_key, uploaded["photo_url"])
        stored_path = Path(self.storage.name) / self.employee.photo_storage_key
        self.assertTrue(stored_path.is_file())
        self.assertIsNone(self.other_employee.photo_storage_key)

        service.delete_own_user_photo(self.db, self.employee)
        self.assertFalse(stored_path.exists())
        self.assertIsNone(self.employee.photo_storage_key)
        self.assertIsNone(self.employee.photo_mime_type)
        self.assertIsNone(self.employee.photo_updated_at)

    def test_admin_can_manage_other_users_but_regular_users_cannot(self):
        with self.assertRaises(HTTPException) as denied:
            service.upload_user_photo(
                self.db,
                self.other_employee.id,
                self.employee,
                "portrait.png",
                "image/png",
                image_bytes("PNG"),
            )
        self.assertEqual(403, denied.exception.status_code)

        service.upload_user_photo(
            self.db,
            self.other_employee.id,
            self.admin,
            "portrait.png",
            "image/png",
            image_bytes("PNG"),
        )
        path, mime_type = service.get_user_photo(
            self.db,
            self.other_employee.id,
            self.admin,
        )
        self.assertTrue(path.is_file())
        self.assertEqual("image/png", mime_type)

        with self.assertRaises(HTTPException) as private:
            service.get_user_photo(
                self.db,
                self.other_employee.id,
                self.employee,
            )
        self.assertEqual(404, private.exception.status_code)

    def test_linked_trainers_reuse_user_photo_and_reject_independent_upload(self):
        service.upload_own_user_photo(
            self.db,
            self.trainer_user,
            "portrait.jpg",
            "image/jpeg",
            image_bytes("JPEG"),
        )
        self.assertTrue(self.linked_trainer.photo_url)
        self.assertIn(f"/trainers/{self.linked_trainer.id}?", self.linked_trainer.photo_url)

        path, mime_type = service.get_trainer_photo(
            self.db,
            self.linked_trainer.id,
            self.trainer_user,
        )
        self.assertTrue(path.is_file())
        self.assertEqual("image/jpeg", mime_type)

        with self.assertRaises(HTTPException) as duplicate:
            service.upload_trainer_photo(
                self.db,
                self.linked_trainer.id,
                self.manager,
                "portrait.jpg",
                "image/jpeg",
                image_bytes("JPEG"),
            )
        self.assertEqual(409, duplicate.exception.status_code)
        self.assertIsNone(self.linked_trainer.photo_storage_key)

    def test_trainer_cannot_read_another_trainers_photo(self):
        service.upload_own_user_photo(
            self.db,
            self.other_trainer_user,
            "portrait.png",
            "image/png",
            image_bytes("PNG"),
        )
        with self.assertRaises(HTTPException) as denied:
            service.get_trainer_photo(
                self.db,
                self.other_linked_trainer.id,
                self.trainer_user,
            )
        self.assertEqual(404, denied.exception.status_code)

    def test_unlinked_trainer_photo_can_be_managed_by_trainer_managers(self):
        service.upload_trainer_photo(
            self.db,
            self.trainer.id,
            self.manager,
            "portrait.webp",
            "image/webp",
            image_bytes("WEBP"),
        )
        self.assertTrue(self.trainer.photo_url)
        path, mime_type = service.get_trainer_photo(
            self.db,
            self.trainer.id,
            self.manager,
        )
        self.assertTrue(path.is_file())
        self.assertEqual("image/webp", mime_type)

        service.delete_trainer_photo(self.db, self.trainer.id, self.manager)
        self.assertFalse(path.exists())
        self.assertIsNone(self.trainer.photo_storage_key)

    def test_failed_database_commit_removes_new_file(self):
        with patch.object(self.db, "commit", side_effect=SQLAlchemyError("failed")):
            with self.assertRaises(HTTPException):
                service.upload_own_user_photo(
                    self.db,
                    self.employee,
                    "portrait.png",
                    "image/png",
                    image_bytes("PNG"),
                )
        self.assertEqual([], list(Path(self.storage.name).iterdir()))
        self.assertIsNone(self.employee.photo_storage_key)


if __name__ == "__main__":
    unittest.main()
