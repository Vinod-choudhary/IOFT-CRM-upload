from app.database.session import SessionLocal

# Register all SQLAlchemy models before querying.
import app.database.models

from app.modules.users.role import Role


DEFAULT_ROLES = [
    {
        "name": "ADMIN",
        "description": "Full system access and administration."
    },
    {
        "name": "MANAGEMENT",
        "description": "Management-level access to CRM operations and reports."
    },
    {
        "name": "REGIONAL_MANAGER",
        "description": "Regional role; access is limited to explicitly configured permissions."
    },
    {
        "name": "INSTITUTIONAL_COORDINATOR",
        "description": "Institutional coordination role; access is limited to explicitly configured permissions."
    },
    {
        "name": "EMPLOYEE",
        "description": "Access for employees and coordinators."
    },
    {
        "name": "TRAINER_COORDINATOR",
        "description": "Manages trainers, assignments, and training schedules."
    },
    {
        "name": "TRAINER",
        "description": "Access to assigned training activities."
    }
]


def seed_roles():
    db = SessionLocal()

    try:
        added_count = 0

        for role_data in DEFAULT_ROLES:
            existing_role = (
                db.query(Role)
                .filter(Role.name == role_data["name"])
                .first()
            )

            if existing_role is None:
                new_role = Role(**role_data)
                db.add(new_role)
                added_count += 1

        db.commit()

        print(f"Role seeding completed. {added_count} new roles added.")

        roles = db.query(Role).order_by(Role.id).all()

        print("\nRegistered system roles:")
        for role in roles:
            print(f"{role.id}. {role.name} - {role.description}")

    except Exception as error:
        db.rollback()
        print(f"Error while seeding roles: {error}")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_roles()