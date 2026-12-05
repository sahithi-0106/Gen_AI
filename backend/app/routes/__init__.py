"""API Route handlers package."""

from app.routes.ai import router as ai_router
from app.routes.analytics import router as analytics_router
from app.routes.dashboard import router as dashboard_router
from app.routes.faculty import router as faculty_router
from app.routes.fdp import router as fdp_router
from app.routes.reports import router as reports_router

__all__ = [
    "ai_router",
    "analytics_router",
    "dashboard_router",
    "faculty_router",
    "fdp_router",
    "reports_router",
]
