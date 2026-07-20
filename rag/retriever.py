"""
rag/retriever.py — ChromaDB vector store wrapper.

Manages the lifecycle of the vector store:
  • add_documents  — index chunked LangChain Documents
  • search         — similarity search for a query string
  • delete_document — remove all chunks for a document_id
  • rebuild        — drop and recreate the entire collection
  • stats          — collection metadata
"""

import os
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain.schema import Document

from config import settings
from rag.embedder import EmbeddingService, get_embedding_service
from utils.logger import get_logger

logger = get_logger(__name__)


class VectorRetriever:
    """
    ChromaDB-backed vector retriever.

    All ChromaDB operations are performed through the low-level
    ``chromadb`` client for full control over metadata and filtering.
    """

    def __init__(self, embedding_service: Optional[EmbeddingService] = None) -> None:
        self._embedder = embedding_service or get_embedding_service()
        self._client = self._init_client()
        self._collection = self._get_or_create_collection()

    # ─── Initialisation ───────────────────────────────────────────────────────
    def _init_client(self) -> chromadb.ClientAPI:
        os.makedirs(settings.CHROMA_PERSIST_DIR, exist_ok=True)
        client = chromadb.PersistentClient(
            path=settings.CHROMA_PERSIST_DIR,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        logger.info(f"ChromaDB client initialised at '{settings.CHROMA_PERSIST_DIR}'.")
        return client

    def _get_or_create_collection(self):
        collection = self._client.get_or_create_collection(
            name=settings.CHROMA_COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            f"Collection '{settings.CHROMA_COLLECTION_NAME}' ready "
            f"({collection.count()} vectors)."
        )
        return collection

    # ─── Indexing ─────────────────────────────────────────────────────────────
    def add_documents(self, documents: List[Document]) -> int:
        """
        Embed and index a list of LangChain ``Document`` objects.

        Returns the number of chunks successfully stored.
        """
        if not documents:
            return 0

        ids, texts, metadatas = [], [], []
        for doc in documents:
            chunk_id = (
                f"{doc.metadata['document_id']}_chunk_{doc.metadata.get('chunk_index', 0)}"
            )
            ids.append(chunk_id)
            texts.append(doc.page_content)
            # ChromaDB requires all metadata values to be str/int/float/bool
            meta = {k: str(v) if not isinstance(v, (int, float, bool)) else v
                    for k, v in doc.metadata.items()}
            metadatas.append(meta)

        embeddings = self._embedder.embed_texts(texts)

        self._collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
        )

        logger.info(f"Indexed {len(documents)} chunks into ChromaDB.")
        return len(documents)

    # ─── Search ───────────────────────────────────────────────────────────────
    def search(
        self,
        query: str,
        top_k: int = settings.TOP_K_RESULTS,
        filter_dict: Optional[Dict] = None,
        threshold: float = settings.SIMILARITY_THRESHOLD,
    ) -> List[Dict]:
        """
        Semantic similarity search.

        Returns a list of dicts with keys:
          id, content, metadata, similarity_score
        sorted by descending relevance, filtered by *threshold*.
        """
        if self._collection.count() == 0:
            logger.warning("Vector store is empty — no results returned.")
            return []

        query_embedding = self._embedder.embed_query(query)

        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, self._collection.count()),
            where=filter_dict,
            include=["documents", "metadatas", "distances"],
        )

        hits = []
        for i, (doc, meta, dist) in enumerate(
            zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            )
        ):
            # ChromaDB cosine distance → similarity score (0–1)
            score = 1.0 - dist
            if score < threshold:
                continue
            hits.append(
                {
                    "id": results["ids"][0][i],
                    "content": doc,
                    "metadata": meta,
                    "similarity_score": round(score, 4),
                }
            )

        hits.sort(key=lambda x: x["similarity_score"], reverse=True)
        logger.debug(f"Retrieved {len(hits)} relevant chunks for query: '{query[:60]}'")
        return hits

    # ─── Management ───────────────────────────────────────────────────────────
    def delete_document(self, document_id: str) -> int:
        """Delete all chunks for the given document_id. Returns deleted count."""
        existing = self._collection.get(
            where={"document_id": document_id},
            include=[],
        )
        ids = existing.get("ids", [])
        if ids:
            self._collection.delete(ids=ids)
            logger.info(f"Deleted {len(ids)} chunks for document '{document_id}'.")
        return len(ids)

    def rebuild(self) -> None:
        """Drop and recreate the ChromaDB collection (full re-index)."""
        self._client.delete_collection(settings.CHROMA_COLLECTION_NAME)
        self._collection = self._get_or_create_collection()
        logger.warning("ChromaDB collection rebuilt from scratch.")

    def stats(self) -> Dict:
        """Return basic statistics about the collection."""
        count = self._collection.count()
        return {
            "collection": settings.CHROMA_COLLECTION_NAME,
            "vector_count": count,
            "persist_dir": settings.CHROMA_PERSIST_DIR,
        }


@lru_cache(maxsize=1)
def get_retriever() -> VectorRetriever:
    """Return a singleton VectorRetriever."""
    return VectorRetriever()
