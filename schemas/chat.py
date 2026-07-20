"""schemas/chat.py — Pydantic schemas for chat / conversation endpoints."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class SourceDocument(BaseModel):
    """A single retrieved source document chunk."""
    document_id: str
    filename: str
    content_snippet: str = Field(..., max_length=500)
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    page_number: Optional[int] = None
    chunk_index: int = 0


class MessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)
    role: str = "user"


class MessageOut(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    sources: Optional[List[SourceDocument]] = None
    confidence_score: Optional[float] = None
    response_time_ms: Optional[int] = None
    tokens_used: Optional[int] = None
    created_at: datetime
    feedback_rating: Optional[str] = None  # populated by join

    model_config = {"from_attributes": True}


class ConversationCreate(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    session_token: Optional[str] = None


class ConversationOut(BaseModel):
    id: str
    user_id: Optional[str]
    title: Optional[str]
    session_token: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0

    model_config = {"from_attributes": True}


class ChatRequest(BaseModel):
    """Payload for the main chat endpoint."""
    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: Optional[str] = None   # None → new conversation
    session_token: Optional[str] = None     # Anonymous session fallback
    use_rag: bool = True                    # Toggle RAG for this turn
    stream: bool = False


class ChatResponse(BaseModel):
    """Response from the main chat endpoint."""
    message_id: str
    conversation_id: str
    response: str
    sources: List[SourceDocument] = []
    confidence_score: float = 0.0
    response_time_ms: int
    tokens_used: int = 0
    follow_up_questions: List[str] = []     # AI-suggested follow-ups


class FeedbackRequest(BaseModel):
    message_id: str
    rating: str = Field(..., pattern="^(positive|negative)$")
    comment: Optional[str] = Field(None, max_length=1000)
