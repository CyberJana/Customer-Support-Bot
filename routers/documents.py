"""
routers/documents.py — Knowledge-base document management endpoints (admin).

POST   /documents/upload     — Upload a file
GET    /documents/           — List all documents
GET    /documents/{id}       — Get document details
DELETE /documents/{id}       — Delete a document
POST   /documents/{id}/reindex — Re-index a document
POST   /documents/rebuild    — Rebuild entire vector index
GET    /documents/search     — Semantic search in the knowledge base
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from database.database import get_db
from rag.retriever import get_retriever
from schemas.document import DocumentCreate, DocumentOut
from schemas.user import UserOut
from services.document_service import DocumentService
from routers.auth import get_admin_user, get_current_user

router = APIRouter(prefix="/documents", tags=["Documents"])

_service = DocumentService()


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    description: Optional[str] = Form(None),
    category: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    admin: UserOut = Depends(get_admin_user),
):
    """Upload a PDF, DOCX, TXT, or Markdown file to the knowledge base."""
    contents = await file.read()
    doc_meta = DocumentCreate(description=description, category=category)
    try:
        return await _service.upload_document(
            db=db,
            file_bytes=contents,
            original_name=file.filename,
            doc_meta=doc_meta,
            uploaded_by=admin.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))


@router.get("/", response_model=List[DocumentOut])
async def list_documents(
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _user: UserOut = Depends(get_current_user),
):
    """List all knowledge-base documents, optionally filtered by category."""
    return await _service.list_documents(db, category=category)


@router.get("/search")
async def search_documents(
    query: str,
    top_k: int = 5,
    _user: UserOut = Depends(get_current_user),
):
    """Semantic search within the knowledge base (returns raw vector hits)."""
    retriever = get_retriever()
    results = retriever.search(query=query, top_k=top_k)
    return {"query": query, "results": results}


@router.get("/stats")
async def vector_stats(_admin: UserOut = Depends(get_admin_user)):
    """Return ChromaDB collection statistics."""
    retriever = get_retriever()
    return retriever.stats()


@router.get("/{doc_id}", response_model=DocumentOut)
async def get_document(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
    _user: UserOut = Depends(get_current_user),
):
    doc = await _service.get_document(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    return doc


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
    _admin: UserOut = Depends(get_admin_user),
):
    success = await _service.delete_document(db, doc_id)
    if not success:
        raise HTTPException(status_code=404, detail="Document not found.")


@router.post("/{doc_id}/reindex", response_model=DocumentOut)
async def reindex_document(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
    _admin: UserOut = Depends(get_admin_user),
):
    """Re-chunk and re-index a specific document."""
    try:
        return await _service.reindex_document(db, doc_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/rebuild", status_code=status.HTTP_200_OK)
async def rebuild_index(
    db: AsyncSession = Depends(get_db),
    _admin: UserOut = Depends(get_admin_user),
):
    """Drop the entire vector index and rebuild it from all stored documents."""
    total_chunks = await _service.rebuild_index(db)
    return {"message": "Index rebuilt successfully.", "total_chunks": total_chunks}
