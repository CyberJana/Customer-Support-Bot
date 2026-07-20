"""
database/database.py — SQLAlchemy engine, session factory, and helpers.
"""

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


# ─── Ensure data directory exists ─────────────────────────────────────────────
os.makedirs("./data", exist_ok=True)


# ─── Async engine (used by FastAPI endpoints) ─────────────────────────────────
# Convert sqlite:/// to sqlite+aiosqlite:///
_async_url = settings.DATABASE_URL.replace("sqlite:///", "sqlite+aiosqlite:///")

async_engine = create_async_engine(
    _async_url,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    echo=settings.DEBUG,
)

AsyncSessionLocal = sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

# ─── Sync engine (used for Alembic migrations and admin scripts) ──────────────
engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    echo=settings.DEBUG,
)

SyncSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# ─── Base class for all models ────────────────────────────────────────────────
class Base(DeclarativeBase):
    pass


# ─── Enable WAL mode for SQLite (better concurrent reads) ────────────────────
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


# ─── Dependency injection for FastAPI ─────────────────────────────────────────
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session, rolling back on error."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# ─── Database initialisation ──────────────────────────────────────────────────
async def init_db() -> None:
    """Create all tables if they don't exist and seed default data."""
    from database import models  # noqa: F401 — registers all table metadata

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    logger.info("Database tables created / verified.")
    await _seed_defaults()


async def _seed_defaults() -> None:
    """Insert default admin user and sample FAQs if the DB is empty."""
    from database.models import User, FAQ
    from utils.security import hash_password

    async with AsyncSessionLocal() as session:
        # Seed admin user
        from sqlalchemy import select

        result = await session.execute(
            select(User).where(User.username == settings.ADMIN_USERNAME)
        )
        if not result.scalar_one_or_none():
            admin = User(
                username=settings.ADMIN_USERNAME,
                email=settings.ADMIN_EMAIL,
                hashed_password=hash_password(settings.ADMIN_PASSWORD),
                role="admin",
                is_active=True,
            )
            session.add(admin)
            logger.info("Default admin user created.")

        # Seed sample FAQs
        result = await session.execute(select(FAQ))
        if not result.scalars().all():
            sample_faqs = [
                FAQ(
                    question="What is your return policy?",
                    answer="We offer a 30-day money-back guarantee on all products. "
                           "Simply contact our support team to initiate a return.",
                    category="Returns",
                    is_active=True,
                ),
                FAQ(
                    question="How do I track my order?",
                    answer="You can track your order by logging into your account and "
                           "visiting the 'My Orders' section, or use the tracking link "
                           "sent to your email.",
                    category="Orders",
                    is_active=True,
                ),
                FAQ(
                    question="What payment methods do you accept?",
                    answer="We accept all major credit cards (Visa, MasterCard, Amex), "
                           "PayPal, Apple Pay, and Google Pay.",
                    category="Payments",
                    is_active=True,
                ),
                FAQ(
                    question="How do I contact customer support?",
                    answer="You can reach our support team 24/7 via this chat bot, "
                           "email at support@example.com, or phone at 1-800-SUPPORT.",
                    category="Support",
                    is_active=True,
                ),
            ]
            session.add_all(sample_faqs)
            logger.info("Sample FAQs seeded.")

        await session.commit()
