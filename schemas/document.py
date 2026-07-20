"""schemas/document.py — Pydantic schemas for knowledge-base documents."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class DocumentCreate(BaseModel):
    description: Optional[str] = Field(None, max_length=1000)
    category: Optional[str] = Field(None, max_length=100)


class DocumentUpdate(BaseModel):
    description: Optional[str] = Field(None, max_length=1000)
    category: Optional[str] = Field(None, max_length=100)


class DocumentOut(BaseModel):
    id: str
    filename: str
    original_name: str
    file_type: str
    file_size_bytes: int
    description: Optional[str]
    category: Optional[str]
    chunk_count: int
    is_indexed: bool
    indexed_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}
