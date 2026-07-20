"""schemas/analytics.py — Pydantic schemas for analytics endpoints."""

from datetime import date, datetime
from typing import Dict, List, Optional

from pydantic import BaseModel


class DailyStats(BaseModel):
    date: str            # ISO date string
    messages: int
    conversations: int
    unique_users: int
    avg_response_time_ms: float
    positive_feedback: int
    negative_feedback: int


class AnalyticsSummary(BaseModel):
    total_conversations: int
    total_messages: int
    total_users: int
    total_documents: int
    avg_response_time_ms: float
    positive_feedback_pct: float
    negative_feedback_pct: float
    daily_stats: List[DailyStats]
    top_categories: List[Dict[str, int]]    # [{"category": str, "count": int}]
    popular_faqs: List[Dict]
