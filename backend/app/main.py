"""
=============================================================
IOFT CRM - MAIN APPLICATION
=============================================================

Project:
    Institutional Operations and Field Training CRM

Backend:
    Python + FastAPI

Database:
    PostgreSQL

ORM:
    SQLAlchemy

Authentication:
    JWT Authentication

Authorization:
    Role-Based Access Control (RBAC)

API Version:
    v1

Purpose:
    Central application entry point.

=============================================================
"""

# =============================================================
# 1. STANDARD LIBRARY IMPORTS
# =============================================================

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone


# =============================================================
# 2. THIRD-PARTY IMPORTS
# =============================================================

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings


# =============================================================
# 3. APPLICATION CONFIGURATION
# =============================================================

PROJECT_NAME = "IOFT CRM"

PROJECT_DESCRIPTION = """
Institutional Operations and Field Training CRM.

A centralized institutional relationship management
platform for managing schools, colleges, leads, trainers,
training programs, collaborations and organizational
activities.

Core capabilities:

- Authentication and authorization
- Permission-scoped global CRM search
- User and role management
- Institution management
- Institution contact management
- Lead management
- Lead follow-up management
- Trainer management
- Trainer skills and availability
- Training program management
- Batch and session management
- Trainer assignments
- School partnerships
- College engagements
- Dashboard and analytics
- Reports and analytics
- Notifications and activity tracking
- Administrative settings
"""

PROJECT_VERSION = "1.0.0"

API_PREFIX = "/api/v1"


# =============================================================
# 4. LOGGING CONFIGURATION
# =============================================================

logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s | "
        "%(levelname)s | "
        "%(name)s | "
        "%(message)s"
    ),
)

logger = logging.getLogger("ioft_crm")


# =============================================================
# 5. APPLICATION LIFECYCLE
# =============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application startup and shutdown lifecycle.
    """

    logger.info("Starting IOFT CRM application.")

    app.state.application_name = PROJECT_NAME
    app.state.application_version = PROJECT_VERSION
    from app.modules.leads.follow_up_scheduler import (
        run_follow_up_reminder_scheduler,
    )

    reminder_task = asyncio.create_task(
        run_follow_up_reminder_scheduler(),
        name="follow-up-reminder-scheduler",
    )
    app.state.follow_up_reminder_task = reminder_task

    logger.info(
        "Application started successfully. Version: %s",
        PROJECT_VERSION,
    )

    try:
        yield

    finally:
        reminder_task.cancel()
        try:
            await reminder_task
        except asyncio.CancelledError:
            pass
        logger.info("Shutting down IOFT CRM application.")


# =============================================================
# 6. INITIALIZE FASTAPI APPLICATION
# =============================================================

app = FastAPI(
    title=PROJECT_NAME,

    description=PROJECT_DESCRIPTION,

    version=PROJECT_VERSION,

    openapi_url=f"{API_PREFIX}/openapi.json",

    docs_url="/docs",

    redoc_url="/redoc",

    lifespan=lifespan,

    contact={
        "name": "IOFT CRM Development Team",
    },

    license_info={
        "name": "Proprietary",
    },
)


# =============================================================
# 7. CORS CONFIGURATION
# =============================================================

app.add_middleware(
    CORSMiddleware,

    allow_origins=settings.CORS_ORIGINS,

    allow_credentials=False,

    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],

    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept",
    ],

    expose_headers=[
        "Content-Disposition",
    ],
)


# =============================================================
# 8. GLOBAL EXCEPTION HANDLER
# =============================================================

@app.exception_handler(Exception)
async def global_exception_handler(
    request: Request,
    exc: Exception,
):
    """
    Handle unexpected application errors.
    """

    logger.error(
        "Unhandled exception on %s %s: %s",
        request.method,
        request.url.path,
        str(exc),
        exc_info=(type(exc), exc, exc.__traceback__),
    )

    return JSONResponse(
        status_code=500,

        content={
            "detail": (
                "An unexpected internal server error occurred."
            )
        },
    )


# =============================================================
# 9. API ROUTER IMPORTS
# =============================================================


# -------------------------------------------------------------
# AUTHENTICATION MODULE
# -------------------------------------------------------------

from app.modules.auth.routes import (
    router as auth_router
)


# -------------------------------------------------------------
# USER MANAGEMENT MODULE
# -------------------------------------------------------------

from app.modules.users.routes import (
    router as users_router
)


# -------------------------------------------------------------
# INSTITUTION MANAGEMENT MODULE
# -------------------------------------------------------------

from app.modules.institutions.routes import (
    router as institutions_router
)

from app.modules.institutions.contact_routes import (
    router as contact_router
)


# -------------------------------------------------------------
# LEAD MANAGEMENT MODULE
# -------------------------------------------------------------

from app.modules.leads.routes import (
    router as leads_router
)


# -------------------------------------------------------------
# LEAD FOLLOW-UP MANAGEMENT MODULE
# -------------------------------------------------------------

from app.modules.leads.follow_up_routes import (
    router as follow_up_router
)


# -------------------------------------------------------------
# TRAINER MANAGEMENT MODULE
# -------------------------------------------------------------

from app.modules.trainers.routes import (
    router as trainers_router
)


# -------------------------------------------------------------
# TRAINING MANAGEMENT MODULE
# -------------------------------------------------------------

from app.modules.training.routes import (
    router as training_router
)


# -------------------------------------------------------------
# LEAD CONVERSION MODULE
# -------------------------------------------------------------

from app.modules.leads.conversion_routes import (
    router as lead_conversion_router
)


# -------------------------------------------------------------
# COLLABORATIONS MANAGEMENT MODULE
# -------------------------------------------------------------

from app.modules.collaborations.routes import (
    router as collaborations_router
)


# -------------------------------------------------------------
# DASHBOARD AND ANALYTICS MODULE
# -------------------------------------------------------------

from app.modules.dashboard.routes import (
    router as dashboard_router
)


# -------------------------------------------------------------
# AUDIT AND ACTIVITY TRACKING MODULE
# -------------------------------------------------------------

from app.modules.audit.routes import (
    router as audit_router
)

# -------------------------------------------------------------
# NOTIFICATIONS
# -------------------------------------------------------------

from app.modules.notifications.routes import (
    router as notifications_router
)


# -------------------------------------------------------------
# REPORTS AND ANALYTICS MODULE
# -------------------------------------------------------------

from app.modules.reports.routes import (
    router as reports_router
)

# -------------------------------------------------------------
# GLOBAL SEARCH MODULE
# -------------------------------------------------------------

from app.modules.search.routes import (
    router as search_router
)


# =============================================================
# 10. CENTRAL API ROUTER REGISTRY
# =============================================================

"""
All application routers are registered centrally.

New modules should follow this pattern:

1. Import the module router.
2. Add the router to API_ROUTERS.
3. Restart the backend.
"""

API_ROUTERS = [

    # Authentication
    auth_router,

    # User Management
    users_router,

    # Institution Management
    institutions_router,

    # Institution Contacts
    contact_router,

    # Lead Management
    leads_router,

    # Lead Follow-up Management
    follow_up_router,

    # Trainer Management
    trainers_router,

    # Training Management
    training_router,

    # Collaborations Management
    collaborations_router,

    # Dashboard and Analytics
    dashboard_router,

    # Audit and Activity Tracking
    audit_router,

    # Notifications
    notifications_router,

    # Lead Conversion
    lead_conversion_router,

    # Reports and Analytics
    reports_router,

    # Global Search
    search_router,

]


# =============================================================
# 11. REGISTER ALL API ROUTERS
# =============================================================

for router in API_ROUTERS:

    app.include_router(
        router,
        prefix=API_PREFIX,
    )

    logger.info(
        "API router registered: %s",
        router.tags if router.tags else "Untitled Router",
    )


# =============================================================
# 12. ROOT ENDPOINT
# =============================================================

@app.get(
    "/",
    tags=["System"],
    summary="Application information",
)
def root():
    """
    Main application information endpoint.
    """

    return {

        "application": PROJECT_NAME,

        "description": (
            "Institutional Operations and Field Training CRM"
        ),

        "version": PROJECT_VERSION,

        "status": "running",

        "api_prefix": API_PREFIX,

        "documentation": "/docs",

        "redoc": "/redoc",

        "health_check": "/health",

    }


# =============================================================
# 13. APPLICATION HEALTH CHECK
# =============================================================

@app.get(
    "/health",
    tags=["System"],
    summary="Application health check",
)
def health_check():
    """
    Basic application health check.
    """

    return {

        "status": "healthy",

        "application": PROJECT_NAME,

        "version": PROJECT_VERSION,

        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

    }


# =============================================================
# 14. API INFORMATION ENDPOINT
# =============================================================

@app.get(
    f"{API_PREFIX}/info",
    tags=["System"],
    summary="API information",
)
def api_information():
    """
    Provides information about registered API modules.
    """

    return {

        "application": PROJECT_NAME,

        "version": PROJECT_VERSION,

        "api_version": "v1",

        "base_path": API_PREFIX,

        "registered_modules": [

            "Authentication",

            "User Management",

            "Institution Management",

            "Institution Contacts",

            "Lead Management",

            "Lead Conversion",

            "Lead Follow-up Management",

            "Trainer Management",

            "Training Management",

            "Collaborations Management",

            "Dashboard and Analytics",

            "Audit Logs and Activity Tracking",

            "Notifications",

            "Reports and Analytics",

            "Global Search",

        ],

        "documentation": "/redoc",

    }


# =============================================================
# 15. APPLICATION CONFIGURATION COMPLETE
# =============================================================

logger.info(
    "%s application configuration completed.",
    PROJECT_NAME,
)