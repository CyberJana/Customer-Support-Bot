"""
services/faq_service.py — FAQ CRUD and search.
"""

from typing import List, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import FAQ
from schemas.faq import FAQCreate, FAQOut, FAQUpdate
from utils.logger import get_logger

logger = get_logger(__name__)


class FAQService:

    @staticmethod
    async def create(db: AsyncSession, faq_in: FAQCreate) -> FAQOut:
        faq = FAQ(**faq_in.model_dump())
        db.add(faq)
        await db.flush()
        logger.info(f"FAQ created: {faq.question[:50]}")
        return FAQOut.model_validate(faq)

    @staticmethod
    async def list_faqs(
        db: AsyncSession,
        category: Optional[str] = None,
        active_only: bool = True,
    ) -> List[FAQOut]:
        q = select(FAQ)
        if active_only:
            q = q.where(FAQ.is_active.is_(True))
        if category:
            q = q.where(FAQ.category == category)
        q = q.order_by(FAQ.view_count.desc())
        result = await db.execute(q)
        return [FAQOut.model_validate(f) for f in result.scalars().all()]

    @staticmethod
    async def get(db: AsyncSession, faq_id: str) -> Optional[FAQOut]:
        result = await db.execute(select(FAQ).where(FAQ.id == faq_id))
        faq = result.scalar_one_or_none()
        if faq:
            # Increment view count
            faq.view_count += 1
            await db.flush()
            return FAQOut.model_validate(faq)
        return None

    @staticmethod
    async def update(
        db: AsyncSession, faq_id: str, faq_in: FAQUpdate
    ) -> Optional[FAQOut]:
        result = await db.execute(select(FAQ).where(FAQ.id == faq_id))
        faq = result.scalar_one_or_none()
        if not faq:
            return None
        update_data = faq_in.model_dump(exclude_none=True)
        for k, v in update_data.items():
            setattr(faq, k, v)
        await db.flush()
        return FAQOut.model_validate(faq)

    @staticmethod
    async def delete(db: AsyncSession, faq_id: str) -> bool:
        result = await db.execute(select(FAQ).where(FAQ.id == faq_id))
        faq = result.scalar_one_or_none()
        if not faq:
            return False
        await db.delete(faq)
        await db.flush()
        return True

    @staticmethod
    async def search(db: AsyncSession, query: str) -> List[FAQOut]:
        """Simple LIKE-based search across question and answer text."""
        pattern = f"%{query}%"
        result = await db.execute(
            select(FAQ).where(
                FAQ.is_active.is_(True),
                (FAQ.question.ilike(pattern)) | (FAQ.answer.ilike(pattern)),
            )
        )
        return [FAQOut.model_validate(f) for f in result.scalars().all()]
