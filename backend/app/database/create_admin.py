from getpass import getpass

from sqlalchemy.exc import IntegrityError

from app.database.session import SessionLocal

# Register all SQLAlchemy models before querying.
import app.database.models

from app.modules.users.role import Role
from app.modules.users.user import User
from app.core.security import hash_password


def create_admin():
    print("\n===== IOFT CRM - Create Admin Account =====\n")

    full_name = input("Enter Admin full name: ").strip()
    email = input("Enter Admin email: ").strip().lower()
    password = getpass("Enter Admin password: ")
    confirm_password = getpass("Confirm Admin password: ")

    if not full_name or not email or not password:
        print("Error: All fields are required.")
        return

    if password != confirm_password:
        print("Error: Passwords do not match.")
        return

    if len(password) < 8:
        print("Error: Password must contain at least 8 characters.")
        return

    db = SessionLocal()

    try:
        existing_user = (
            db.query(User)
            .filter(User.email == email)
            .first()
        )

        if existing_user:
            print("Error: An account with this email already exists.")
            return

        admin_role = (
            db.query(Role)
            .filter(Role.name == "ADMIN")
            .first()
        )

        if admin_role is None:
            print("Error: ADMIN role not found. Run seed_roles.py first.")
            return

        admin = User(
            full_name=full_name,
            email=email,
            hashed_password=hash_password(password),
            role_id=admin_role.id,
            is_active=True
        )

        db.add(admin)
        db.commit()
        db.refresh(admin)

        print("\nAdmin account created successfully!")
        print(f"User ID: {admin.id}")
        print(f"Name: {admin.full_name}")
        print(f"Email: {admin.email}")
        print(f"Role: {admin_role.name}")
        print(f"Active: {admin.is_active}")

    except IntegrityError:
        db.rollback()
        print("Error: Account could not be created. The email may already exist.")

    except Exception as error:
        db.rollback()
        print(f"Error creating Admin account: {error}")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    create_admin()
    