"""
routers/chat.py — Chat conversation endpoints.

POST /chat/           — Send a message (main chat endpoint)
GET  /chat/conversations     — List conversations for current user
GET  /chat/{conv_id}/messages — Get messages for a conversation
POST /chat/feedback   — Submit thumbs-up/down feedback
DELETE /chat/{conv_id} — Archive/delete a conversation
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database.database import get_db
from database.models import Conversation
from schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationOut,
    FeedbackRequest,
    MessageOut,
)
from schemas.user import UserOut
from services.chat_service import ChatService
from routers.auth import get_current_user

router = APIRouter(prefix="/chat", tags=["Chat"])

_service = ChatService()


@router.post("/", response_model=ChatResponse, status_code=status.HTTP_200_OK)
async def send_message(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[UserOut] = Depends(
        # Optional auth — anonymous users can still chat
        lambda token=None, db=None: None
    ),
):
    """
    Main chat endpoint.  Sends a user message through the RAG pipeline
    and returns the AI response with sources and confidence score.
    """
    try:
        user_id = current_user.id if current_user else None
        return await _service.chat(db=db, request=request, user_id=user_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chat failed: {str(exc)}",
        )


@router.post("/authenticated", response_model=ChatResponse)
async def send_message_auth(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: UserOut = Depends(get_current_user),
):
    """Authenticated version of the chat endpoint."""
    try:
        return await _service.chat(db=db, request=request, user_id=current_user.id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chat failed: {str(exc)}",
        )


@router.get("/{conversation_id}/messages", response_model=List[MessageOut])
async def get_messages(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Return all messages for a specific conversation."""
    messages = await _service.get_messages(db, conversation_id)
    if messages is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return messages


@router.post("/feedback", status_code=status.HTTP_204_NO_CONTENT)
async def submit_feedback(
    payload: FeedbackRequest,
    db: AsyncSession = Depends(get_db),
):
    """Submit a thumbs-up or thumbs-down rating for an assistant message."""
    success = await _service.submit_feedback(
        db=db,
        message_id=payload.message_id,
        rating=payload.rating,
        comment=payload.comment,
    )
    if not success:
        raise HTTPException(status_code=404, detail="Message not found.")
