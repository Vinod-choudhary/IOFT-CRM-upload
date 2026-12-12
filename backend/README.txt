IOFT CRM backend

The canonical setup guide is the repository-root README.md. It documents
PostgreSQL configuration, environment variables, migrations, role setup,
local FastAPI startup, and validation commands.

The backend reads DATABASE_URL, SECRET_KEY, ALGORITHM,
ACCESS_TOKEN_EXPIRE_MINUTES, and CORS_ORIGINS from the repository-root .env.
Do not commit that file. Run the API from this directory with:

    .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

Database migrations and role/admin creation modify the configured database.
Confirm the target before running those commands.
