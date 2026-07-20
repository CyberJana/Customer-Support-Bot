"""
services/document_service.py — Knowledge-base document management.

Handles file upload, chunking, indexing, and deletion.
"""

import os
import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import AnalyticsEvent, Document
from rag.chunker import DocumentChunker
from rag.retriever import VectorRetriever, get_retriever
from schemas.document import DocumentCreate, DocumentOut
from utils.helpers import extract_file_extension, human_file_size
from utils.logger import get_logger

logger = get_logger(__name__)

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)


class DocumentService:

    def __init__(self, retriever: Optional[VectorRetriever] = None) -> None:
        self._retriever = retriever or get_retriever()
        self._chunker = DocumentChunker()

    # ─── Upload ───────────────────────────────────────────────────────────────
    async def upload_document(
        self,
        db: AsyncSession,
        file_bytes: bytes,
        original_name: str,
        doc_meta: DocumentCreate,
        uploaded_by: Optional[str] = None,
    ) -> DocumentOut:
        """Save file, chunk it, index it, and persist metadata to DB."""
        ext = extract_file_extension(original_name)
        if ext not in settings.ALLOWED_EXTENSIONS:
            raise ValueError(f"File type '.{ext}' is not allowed.")

        max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
        if len(file_bytes) > max_bytes:
            raise ValueError(
                f"File exceeds maximum size of {settings.MAX_FILE_SIZE_MB} MB."
            )

        # Save to disk with a unique filename
        doc_id = str(uuid.uuid4())
        safe_name = f"{doc_id}.{ext}"
        file_path = os.path.join(settings.UPLOAD_DIR, safe_name)
        with open(file_path, "wb") as fh:
            fh.write(file_bytes)

        # Create DB record
        doc = Document(
            id=doc_id,
            filename=safe_name,
            original_name=original_name,
            file_type=ext,
            file_size_bytes=len(file_bytes),
            file_path=file_path,
            description=doc_meta.description,
            category=doc_meta.category,
            uploaded_by=uploaded_by,
            is_indexed=False,
        )
        db.add(doc)
        await db.flush()

        # Chunk + index
        chunk_count = await self._index_document(doc_id, file_path, ext, original_name)
        doc.chunk_count = chunk_count
        doc.is_indexed = True
        doc.indexed_at = datetime.utcnow()

        db.add(AnalyticsEvent(
            event_type="document_upload",
            user_id=uploaded_by,
            metadata_json=f'{{"filename": "{original_name}", "chunks": {chunk_count}}}',
        ))

        await db.flush()
        logger.info(
            f"Document '{original_name}' uploaded and indexed "
            f"({chunk_count} chunks, {human_file_size(len(file_bytes))})."
        )
        return DocumentOut.model_validate(doc)

    async def _index_document(
        self, doc_id: str, file_path: str, ext: str, original_name: str
    ) -> int:
        """Chunk and index a file into the vector store. Returns chunk count."""
        chunks = self._chunker.chunk_file(
            file_path=file_path,
            document_id=doc_id,
            metadata={"original_name": original_name},
        )
        if chunks:
            return self._retriever.add_documents(chunks)
        return 0

    # ─── List / Get ───────────────────────────────────────────────────────────
    async def list_documents(
        self, db: AsyncSession, category: Optional[str] = None
    ) -> List[DocumentOut]:
        q = select(Document)
        if category:
            q = q.where(Document.category == category)
        q = q.order_by(Document.created_at.desc())
        result = await db.execute(q)
        return [DocumentOut.model_validate(d) for d in result.scalars().all()]

    async def get_document(self, db: AsyncSession, doc_id: str) -> Optional[DocumentOut]:
        result = await db.execute(select(Document).where(Document.id == doc_id))
        doc = result.scalar_one_or_none()
        return DocumentOut.model_validate(doc) if doc else None

    # ─── Delete ───────────────────────────────────────────────────────────────
    async def delete_document(self, db: AsyncSession, doc_id: str) -> bool:
        """Delete a document from DB, disk, and vector store."""
        result = await db.execute(select(Document).where(Document.id == doc_id))
        doc = result.scalar_one_or_none()
        if not doc:
            return False

        # Remove from vector store
        self._retriever.delete_document(doc_id)

        # Remove from disk
        if os.path.exists(doc.file_path):
            os.remove(doc.file_path)

        await db.delete(doc)
        await db.flush()
        logger.info(f"Document '{doc.original_name}' deleted.")
        return True

    # ─── Re-index ─────────────────────────────────────────────────────────────
    async def reindex_document(self, db: AsyncSession, doc_id: str) -> DocumentOut:
        """Re-chunk and re-index an existing document."""
        result = await db.execute(select(Document).where(Document.id == doc_id))
        doc = result.scalar_one_or_none()
        if not doc:
            raise ValueError(f"Document {doc_id} not found.")

        self._retriever.delete_document(doc_id)
        chunk_count = await self._index_document(
            doc_id, doc.file_path, doc.file_type, doc.original_name
        )
        doc.chunk_count = chunk_count
        doc.is_indexed = True
        doc.indexed_at = datetime.utcnow()
        await db.flush()
        logger.info(f"Document '{doc.original_name}' re-indexed ({chunk_count} chunks).")
        return DocumentOut.model_validate(doc)

    # ─── Rebuild all ──────────────────────────────────────────────────────────
    async def rebuild_index(self, db: AsyncSession) -> int:
        """Drop the entire vector store and re-index all documents."""
        self._retriever.rebuild()
        result = await db.execute(select(Document))
        docs = result.scalars().all()
        total_chunks = 0
        for doc in docs:
            if os.path.exists(doc.file_path):
                count = await self._index_document(
                    doc.id, doc.file_path, doc.file_type, doc.original_name
                )
                doc.chunk_count = count
                doc.is_indexed = True
                doc.indexed_at = datetime.utcnow()
                total_chunks += count
        await db.flush()
        logger.warning(f"Full re-index complete: {len(docs)} docs, {total_chunks} chunks.")
        return total_chunks
