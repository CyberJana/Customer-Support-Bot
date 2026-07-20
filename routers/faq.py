"""
routers/faq.py — FAQ CRUD endpoints.

GET    /faq/           — List active FAQs
GET    /faq/search     — Search FAQs by text
GET    /faq/{id}       — Get single FAQ (increments view count)
POST   /faq/           — Create FAQ (admin)
PUT    /faq/{id}       — Update FAQ (admin)
DELETE /faq/{id}       — Delete FAQ (admin)
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from database.database import get_db
from schemas.faq import FAQCreate, FAQOut, FAQUpdate
from schemas.user import UserOut
from services.faq_service import FAQService
from routers.auth import get_admin_user

router = APIRouter(prefix="/faq", tags=["FAQs"])


@router.get("/", response_model=List[FAQOut])
async def list_faqs(
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Return all active FAQs, optionally filtered by category."""
    return await FAQService.list_faqs(db, category=category, active_only=True)


@router.get("/search", response_model=List[FAQOut])
async def search_faqs(query: str, db: AsyncSession = Depends(get_db)):
    """Full-text search across FAQ questions and answers."""
    return await FAQService.search(db, query)


@router.get("/{faq_id}", response_model=FAQOut)
async def get_faq(faq_id: str, db: AsyncSession = Depends(get_db)):
    faq = await FAQService.get(db, faq_id)
    if not faq:
        raise HTTPException(status_code=404, detail="FAQ not found.")
    return faq


@router.post("/", response_model=FAQOut, status_code=status.HTTP_201_CREATED)
async def create_faq(
    faq_in: FAQCreate,
    db: AsyncSession = Depends(get_db),
    _admin: UserOut = Depends(get_admin_user),
):
    return await FAQService.create(db, faq_in)


@router.put("/{faq_id}", response_model=FAQOut)
async def update_faq(
    faq_id: str,
    faq_in: FAQUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: UserOut = Depends(get_admin_user),
):
    updated = await FAQService.update(db, faq_id, faq_in)
    if not updated:
        raise HTTPException(status_code=404, detail="FAQ not found.")
    return updated


@router.delete("/{faq_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_faq(
    faq_id: str,
    db: AsyncSession = Depends(get_db),
    _admin: UserOut = Depends(get_admin_user),
):
    success = await FAQService.delete(db, faq_id)
    if not success:
        raise HTTPException(status_code=404, detail="FAQ not found.")
