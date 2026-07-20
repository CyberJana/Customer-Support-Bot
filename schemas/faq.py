"""schemas/faq.py — Pydantic schemas for FAQ endpoints."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class FAQCreate(BaseModel):
    question: str = Field(..., min_length=10, max_length=1000)
    answer: str = Field(..., min_length=10, max_length=5000)
    category: Optional[str] = Field(None, max_length=100)
    tags: Optional[str] = Field(None, max_length=500)   # Comma-separated


class FAQUpdate(BaseModel):
    question: Optional[str] = Field(None, min_length=10, max_length=1000)
    answer: Optional[str] = Field(None, min_length=10, max_length=5000)
    category: Optional[str] = Field(None, max_length=100)
    tags: Optional[str] = Field(None, max_length=500)
    is_active: Optional[bool] = None


class FAQOut(BaseModel):
    id: str
    question: str
    answer: str
    category: Optional[str]
    tags: Optional[str]
    view_count: int
    helpful_count: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
