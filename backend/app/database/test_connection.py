from app.database.session import engine

try:
    with engine.connect() as connection:
        print("IOFT CRM PostgreSQL connection successful!")
except Exception as error:
    print(f"Database connection failed: {error}")