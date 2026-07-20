"""
rag/embedder.py — Embedding service wrapper.

Supports two backends:
  • "sentence_transformers" — local model, no API key required (default)
  • "openai"               — uses the OpenAI Embeddings API

The public interface is identical for both backends so the rest of the
codebase never needs to know which one is active.
"""

from functools import lru_cache
from typing import List

from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


class EmbeddingService:
    """Generate text embeddings using the configured backend."""

    def __init__(self) -> None:
        self.provider = settings.EMBEDDING_PROVIDER
        self._model = self._init_model()

    # ─── Initialisation ───────────────────────────────────────────────────────
    def _init_model(self):
        if self.provider == "sentence_transformers":
            return self._init_st()
        elif self.provider == "openai":
            return self._init_openai()
        else:
            raise ValueError(f"Unknown embedding provider: {self.provider}")

    def _init_st(self):
        from sentence_transformers import SentenceTransformer

        logger.info(f"Loading SentenceTransformer model '{settings.EMBEDDING_MODEL}' …")
        model = SentenceTransformer(settings.EMBEDDING_MODEL)
        logger.info("SentenceTransformer model ready.")
        return model

    def _init_openai(self):
        from langchain_openai import OpenAIEmbeddings

        logger.info("Initialising OpenAI Embeddings …")
        return OpenAIEmbeddings(
            model=settings.OPENAI_EMBEDDING_MODEL,
            openai_api_key=settings.OPENAI_API_KEY,
            openai_api_base=settings.OPENAI_BASE_URL,
        )

    # ─── Public API ───────────────────────────────────────────────────────────
    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Return a list of embedding vectors for the given texts."""
        if not texts:
            return []

        if self.provider == "sentence_transformers":
            embeddings = self._model.encode(
                texts,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return embeddings.tolist()

        elif self.provider == "openai":
            return self._model.embed_documents(texts)

    def embed_query(self, text: str) -> List[float]:
        """Return a single embedding vector for a query string."""
        if self.provider == "sentence_transformers":
            vec = self._model.encode(
                text,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return vec.tolist()
        elif self.provider == "openai":
            return self._model.embed_query(text)

    @property
    def dimension(self) -> int:
        """Return the embedding vector dimension."""
        if self.provider == "sentence_transformers":
            return self._model.get_sentence_embedding_dimension()
        return 1536  # Default OpenAI ada-002 dimension


@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    """Return a singleton EmbeddingService (cached for the process lifetime)."""
    return EmbeddingService()
