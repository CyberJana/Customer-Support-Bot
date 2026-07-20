"""
routers/analytics.py — Analytics dashboard endpoints (admin only).

GET /analytics/summary — Full analytics summary
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from database.database import get_db
from schemas.analytics import AnalyticsSummary
from schemas.user import UserOut
from services.analytics_service import AnalyticsService
from routers.auth import get_admin_user

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/summary", response_model=AnalyticsSummary)
async def get_analytics_summary(
    db: AsyncSession = Depends(get_db),
    _admin: UserOut = Depends(get_admin_user),
):
    """Return comprehensive analytics data for the admin dashboard."""
    return await AnalyticsService.get_summary(db)
