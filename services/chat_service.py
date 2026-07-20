"""
services/chat_service.py — Business logic for chat conversations.

Coordinates:
  • Creating / retrieving conversations
  • Persisting user and assistant messages
  • Calling the RAG pipeline
  • Logging analytics events
"""

import json
import uuid
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import AnalyticsEvent, Conversation, Feedback, Message
from rag.pipeline import RAGPipeline
from schemas.chat import ChatRequest, ChatResponse, MessageOut, SourceDocument
from utils.helpers import generate_session_token, safe_json_dumps, safe_json_loads
from utils.logger import get_logger

logger = get_logger(__name__)


class ChatService:

    def __init__(self, rag_pipeline: Optional[RAGPipeline] = None) -> None:
        self._rag = rag_pipeline or RAGPipeline()

    # ─── Conversations ────────────────────────────────────────────────────────
    async def get_or_create_conversation(
        self,
        db: AsyncSession,
        conversation_id: Optional[str],
        session_token: Optional[str],
        user_id: Optional[str],
    ) -> Conversation:
        """Return an existing conversation or create a new one."""
        if conversation_id:
            result = await db.execute(
                select(Conversation).where(Conversation.id == conversation_id)
            )
            conv = result.scalar_one_or_none()
            if conv:
                return conv

        # New conversation
        token = session_token or generate_session_token()
        conv = Conversation(
            user_id=user_id,
            session_token=token,
            title="New Conversation",
        )
        db.add(conv)
        await db.flush()
        logger.info(f"Created conversation {conv.id}.")
        return conv

    async def get_conversation_history(
        self, db: AsyncSession, conversation_id: str, limit: int = 20
    ) -> List[Dict]:
        """Return the last *limit* turns as plain dicts for the LLM."""
        result = await db.execute(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.role.in_(["user", "assistant"]),
            )
            .order_by(Message.created_at.desc())
            .limit(limit)
        )
        rows = result.scalars().all()
        rows.reverse()
        return [{"role": m.role, "content": m.content} for m in rows]

    # ─── Core chat ────────────────────────────────────────────────────────────
    async def chat(
        self,
        db: AsyncSession,
        request: ChatRequest,
        user_id: Optional[str] = None,
    ) -> ChatResponse:
        """
        Process a user message through the RAG pipeline and persist everything.
        """
        # 1 — Get / create conversation
        conv = await self.get_or_create_conversation(
            db=db,
            conversation_id=request.conversation_id,
            session_token=request.session_token,
            user_id=user_id,
        )

        # 2 — Persist user message
        user_msg = Message(
            conversation_id=conv.id,
            role="user",
            content=request.message,
        )
        db.add(user_msg)
        await db.flush()

        # 3 — Retrieve conversation history for memory
        history = await self.get_conversation_history(db, conv.id, limit=12)
        # Exclude the message we just inserted from history
        history = [h for h in history if h["content"] != request.message]

        # 4 — Run RAG pipeline
        try:
            result = await self._rag.run(
                query=request.message,
                history=history,
                use_rag=request.use_rag,
            )
        except Exception as exc:
            logger.error(f"RAG pipeline error: {exc}", exc_info=True)
            raise

        # 5 — Persist assistant message
        sources_json = safe_json_dumps(result["sources"])
        assistant_msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content=result["response"],
            sources=sources_json,
            confidence_score=result["confidence_score"],
            response_time_ms=result["response_time_ms"],
            tokens_used=result["tokens_used"],
        )
        db.add(assistant_msg)

        # 6 — Auto-title the conversation from the first user message
        if not conv.title or conv.title == "New Conversation":
            title = request.message[:60] + ("…" if len(request.message) > 60 else "")
            conv.title = title

        # 7 — Log analytics
        db.add(
            AnalyticsEvent(
                event_type="chat_message",
                user_id=user_id,
                session_token=conv.session_token,
                conversation_id=conv.id,
                metadata_json=safe_json_dumps(
                    {
                        "query_length": len(request.message),
                        "source_count": len(result["sources"]),
                        "confidence": result["confidence_score"],
                        "use_rag": request.use_rag,
                    }
                ),
                response_time_ms=result["response_time_ms"],
            )
        )
        await db.flush()

        # 8 — Build response
        sources = [SourceDocument(**s) for s in result["sources"]]
        return ChatResponse(
            message_id=assistant_msg.id,
            conversation_id=conv.id,
            response=result["response"],
            sources=sources,
            confidence_score=result["confidence_score"],
            response_time_ms=result["response_time_ms"],
            tokens_used=result["tokens_used"],
            follow_up_questions=result["follow_up_questions"],
        )

    # ─── Message listing ──────────────────────────────────────────────────────
    async def get_messages(
        self, db: AsyncSession, conversation_id: str
    ) -> List[MessageOut]:
        result = await db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at)
        )
        msgs = result.scalars().all()
        output = []
        for m in msgs:
            sources = safe_json_loads(m.sources, [])
            feedback_rating = None
            if m.feedback:
                feedback_rating = m.feedback.rating
            output.append(
                MessageOut(
                    id=m.id,
                    conversation_id=m.conversation_id,
                    role=m.role,
                    content=m.content,
                    sources=[SourceDocument(**s) for s in sources] if sources else None,
                    confidence_score=m.confidence_score,
                    response_time_ms=m.response_time_ms,
                    tokens_used=m.tokens_used,
                    created_at=m.created_at,
                    feedback_rating=feedback_rating,
                )
            )
        return output

    # ─── Feedback ─────────────────────────────────────────────────────────────
    async def submit_feedback(
        self,
        db: AsyncSession,
        message_id: str,
        rating: str,
        comment: Optional[str] = None,
    ) -> bool:
        """Store feedback for an assistant message.  Returns True on success."""
        result = await db.execute(select(Message).where(Message.id == message_id))
        msg = result.scalar_one_or_none()
        if not msg or msg.role != "assistant":
            return False

        # Upsert feedback
        if msg.feedback:
            msg.feedback.rating = rating
            msg.feedback.comment = comment
        else:
            fb = Feedback(message_id=message_id, rating=rating, comment=comment)
            db.add(fb)

        logger.info(f"Feedback '{rating}' recorded for message {message_id}.")
        return True
