"""
rag/chunker.py — Document loading and recursive text chunking.

Supports PDF, DOCX, TXT, and Markdown files.
Uses LangChain's RecursiveCharacterTextSplitter for smart splitting
that tries to break at paragraph / sentence / word boundaries.
"""

import os
from pathlib import Path
from typing import Dict, List, Optional

from langchain.schema import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter

from config import settings
from utils.helpers import clean_text, extract_file_extension
from utils.logger import get_logger

logger = get_logger(__name__)


class DocumentChunker:
    """Load a document file and split it into overlapping text chunks."""

    def __init__(
        self,
        chunk_size: int = settings.CHUNK_SIZE,
        chunk_overlap: int = settings.CHUNK_OVERLAP,
    ) -> None:
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""],
            add_start_index=True,
        )

    # ─── Public API ───────────────────────────────────────────────────────────
    def chunk_file(
        self,
        file_path: str,
        document_id: str,
        metadata: Optional[Dict] = None,
    ) -> List[Document]:
        """
        Load *file_path*, split into chunks, and return a list of
        LangChain ``Document`` objects with enriched metadata.
        """
        ext = extract_file_extension(file_path)
        raw_text = self._load_file(file_path, ext)

        if not raw_text.strip():
            logger.warning(f"File {file_path} produced empty text — skipping.")
            return []

        base_meta = {
            "document_id": document_id,
            "filename": os.path.basename(file_path),
            "file_type": ext,
            "source": file_path,
        }
        if metadata:
            base_meta.update(metadata)

        docs = self.splitter.create_documents(
            texts=[raw_text],
            metadatas=[base_meta],
        )

        # Enrich each chunk with a sequential index
        for i, doc in enumerate(docs):
            doc.metadata["chunk_index"] = i
            doc.metadata["chunk_total"] = len(docs)
            doc.page_content = clean_text(doc.page_content)

        logger.info(f"Chunked '{os.path.basename(file_path)}' → {len(docs)} chunks.")
        return docs

    def chunk_text(
        self,
        text: str,
        document_id: str,
        filename: str = "inline_text",
        metadata: Optional[Dict] = None,
    ) -> List[Document]:
        """Split a raw text string into chunks (for programmatic use)."""
        base_meta = {
            "document_id": document_id,
            "filename": filename,
            "file_type": "txt",
            "source": filename,
        }
        if metadata:
            base_meta.update(metadata)

        docs = self.splitter.create_documents(
            texts=[clean_text(text)],
            metadatas=[base_meta],
        )
        for i, doc in enumerate(docs):
            doc.metadata["chunk_index"] = i
            doc.metadata["chunk_total"] = len(docs)
        return docs

    # ─── Private loaders ──────────────────────────────────────────────────────
    def _load_file(self, path: str, ext: str) -> str:
        loaders = {
            "pdf": self._load_pdf,
            "docx": self._load_docx,
            "txt": self._load_txt,
            "md": self._load_txt,
        }
        loader = loaders.get(ext)
        if not loader:
            raise ValueError(f"Unsupported file type: .{ext}")
        return loader(path)

    def _load_pdf(self, path: str) -> str:
        from pypdf import PdfReader

        reader = PdfReader(path)
        pages = []
        for page_num, page in enumerate(reader.pages, 1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append(f"[Page {page_num}]\n{text}")
        return "\n\n".join(pages)

    def _load_docx(self, path: str) -> str:
        from docx import Document as DocxDocument

        doc = DocxDocument(path)
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n\n".join(paragraphs)

    def _load_txt(self, path: str) -> str:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
