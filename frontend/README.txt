IOFT CRM frontend

The canonical setup guide is the repository-root README.md. It documents
dependency installation, local development, build, and lint commands.

Vite reads VITE_API_BASE_URL from frontend/.env. Copy .env.example to .env in
this directory before starting the development server. The default API URL is
http://127.0.0.1:8000/api/v1.

Only non-secret values prefixed with VITE_ are exposed to browser code.
