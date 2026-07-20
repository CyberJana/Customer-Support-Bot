"""
services/analytics_service.py — Compute and return analytics data.
"""

from datetime import datetime, timedelta
from typing import List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import AnalyticsEvent, Conversation, Document, Feedback, Message, User
from schemas.analytics import AnalyticsSummary, DailyStats
from utils.logger import get_logger

logger = get_logger(__name__)


class AnalyticsService:

    @staticmethod
    async def get_summary(db: AsyncSession) -> AnalyticsSummary:
        """Aggregate all dashboard metrics."""

        # ── Totals ────────────────────────────────────────────────────────────
        total_conversations = (
            await db.scalar(select(func.count(Conversation.id)))
        ) or 0
        total_messages = (
            await db.scalar(select(func.count(Message.id)).where(Message.role == "user"))
        ) or 0
        total_users = (await db.scalar(select(func.count(User.id)))) or 0
        total_documents = (await db.scalar(select(func.count(Document.id)))) or 0

        # ── Avg response time ─────────────────────────────────────────────────
        avg_rt = (
            await db.scalar(
                select(func.avg(Message.response_time_ms)).where(
                    Message.role == "assistant",
                    Message.response_time_ms.isnot(None),
                )
            )
        ) or 0.0

        # ── Feedback ──────────────────────────────────────────────────────────
        total_fb = (await db.scalar(select(func.count(Feedback.id)))) or 0
        pos_fb = (
            await db.scalar(
                select(func.count(Feedback.id)).where(Feedback.rating == "positive")
            )
        ) or 0
        neg_fb = total_fb - pos_fb
        pos_pct = (pos_fb / total_fb * 100) if total_fb else 0.0
        neg_pct = (neg_fb / total_fb * 100) if total_fb else 0.0

        # ── Daily stats (last 30 days) ─────────────────────────────────────
        daily_stats = await AnalyticsService._daily_stats(db, days=30)

        # ── Top categories ────────────────────────────────────────────────────
        from database.models import FAQ
        cat_result = await db.execute(
            select(FAQ.category, func.count(FAQ.id).label("count"))
            .where(FAQ.is_active.is_(True), FAQ.category.isnot(None))
            .group_by(FAQ.category)
            .order_by(func.count(FAQ.id).desc())
            .limit(5)
        )
        top_categories = [
            {"category": row[0], "count": row[1]} for row in cat_result.all()
        ]

        # ── Popular FAQs ──────────────────────────────────────────────────────
        faq_result = await db.execute(
            select(FAQ.question, FAQ.view_count)
            .where(FAQ.is_active.is_(True))
            .order_by(FAQ.view_count.desc())
            .limit(5)
        )
        popular_faqs = [
            {"question": r[0], "view_count": r[1]} for r in faq_result.all()
        ]

        return AnalyticsSummary(
            total_conversations=total_conversations,
            total_messages=total_messages,
            total_users=total_users,
            total_documents=total_documents,
            avg_response_time_ms=round(avg_rt, 2),
            positive_feedback_pct=round(pos_pct, 1),
            negative_feedback_pct=round(neg_pct, 1),
            daily_stats=daily_stats,
            top_categories=top_categories,
            popular_faqs=popular_faqs,
        )

    @staticmethod
    async def _daily_stats(db: AsyncSession, days: int = 30) -> List[DailyStats]:
        """Return per-day stats for the last *days* days."""
        since = datetime.utcnow() - timedelta(days=days)

        # Messages per day (SQLite date format)
        msg_result = await db.execute(
            select(
                func.strftime("%Y-%m-%d", Message.created_at).label("day"),
                func.count(Message.id).label("count"),
            )
            .where(Message.created_at >= since, Message.role == "user")
            .group_by("day")
            .order_by("day")
        )
        msg_by_day = {r[0]: r[1] for r in msg_result.all()}

        # Conversations per day
        conv_result = await db.execute(
            select(
                func.strftime("%Y-%m-%d", Conversation.created_at).label("day"),
                func.count(Conversation.id).label("count"),
            )
            .where(Conversation.created_at >= since)
            .group_by("day")
            .order_by("day")
        )
        conv_by_day = {r[0]: r[1] for r in conv_result.all()}

        # Avg response time per day
        rt_result = await db.execute(
            select(
                func.strftime("%Y-%m-%d", Message.created_at).label("day"),
                func.avg(Message.response_time_ms).label("avg_rt"),
            )
            .where(
                Message.created_at >= since,
                Message.role == "assistant",
                Message.response_time_ms.isnot(None),
            )
            .group_by("day")
        )
        rt_by_day = {r[0]: r[1] for r in rt_result.all()}

        # Feedback per day
        fb_pos_result = await db.execute(
            select(
                func.strftime("%Y-%m-%d", Feedback.created_at).label("day"),
                func.count(Feedback.id).label("count"),
            )
            .where(Feedback.created_at >= since, Feedback.rating == "positive")
            .group_by("day")
        )
        fb_pos = {r[0]: r[1] for r in fb_pos_result.all()}

        fb_neg_result = await db.execute(
            select(
                func.strftime("%Y-%m-%d", Feedback.created_at).label("day"),
                func.count(Feedback.id).label("count"),
            )
            .where(Feedback.created_at >= since, Feedback.rating == "negative")
            .group_by("day")
        )
        fb_neg = {r[0]: r[1] for r in fb_neg_result.all()}

        # Merge all days
        all_days = set(msg_by_day) | set(conv_by_day)
        result = []
        for day in sorted(all_days):
            result.append(
                DailyStats(
                    date=day,
                    messages=msg_by_day.get(day, 0),
                    conversations=conv_by_day.get(day, 0),
                    unique_users=0,  # Would require session join
                    avg_response_time_ms=round(rt_by_day.get(day) or 0, 2),
                    positive_feedback=fb_pos.get(day, 0),
                    negative_feedback=fb_neg.get(day, 0),
                )
            )
        return result
