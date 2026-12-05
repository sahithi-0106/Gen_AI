"""
Dashboard API Router.

Exposes the institutional overview endpoint aggregating faculty counts,
FDP participation totals, distributions, and recent activity.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.dashboard import DashboardStatsResponse
from app.services import analytics_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "/",
    response_model=DashboardStatsResponse,
    summary="Get overall dashboard statistics",
)
def get_dashboard_statistics(
    recent_limit: int = Query(
        default=5, ge=1, le=50, description="Number of recent FDP records to return."
    ),
    db: Session = Depends(get_db),
) -> DashboardStatsResponse:
    """
    Return aggregated institutional statistics calculated directly from
    database records. Empty databases return valid zero values.
    """
    return analytics_service.get_dashboard_stats(db, recent_limit=recent_limit)
