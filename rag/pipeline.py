"""
rag/pipeline.py — End-to-end RAG pipeline.

Flow:
  1. Retrieve top-k relevant chunks from ChromaDB
  2. Build a context-aware prompt using the retrieved text
  3. Generate a response via the LLM (OpenAI-compatible API)
  4. Return the response with source citations and a confidence score

Conversation memory is handled by storing the last N turns and
prepending them as chat history in the system prompt.
"""

import time
from typing import AsyncGenerator, Dict, List, Optional, Tuple

from langchain.schema import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from config import settings
from prompts.templates import (
    CHAT_WITH_CONTEXT_TEMPLATE,
    CHAT_WITHOUT_CONTEXT_TEMPLATE,
    SYSTEM_PROMPT,
)
from rag.retriever import VectorRetriever, get_retriever
from utils.helpers import safe_json_dumps
from utils.logger import get_logger

logger = get_logger(__name__)

# Maximum number of previous turns kept in memory
MEMORY_WINDOW = 6


class RAGPipeline:
    """
    Orchestrates retrieval + generation.

    Usage:
        pipeline = RAGPipeline()
        result = await pipeline.run(query="...", history=[...])
    """

    def __init__(self, retriever: Optional[VectorRetriever] = None) -> None:
        self._retriever = retriever or get_retriever()
        self._llm = self._init_llm()

    def _init_llm(self) -> ChatOpenAI:
        return ChatOpenAI(
            model=settings.LLM_MODEL,
            temperature=settings.LLM_TEMPERATURE,
            max_tokens=settings.LLM_MAX_TOKENS,
            openai_api_key=settings.OPENAI_API_KEY,
            openai_api_base=settings.OPENAI_BASE_URL,
            streaming=settings.LLM_STREAMING,
        )

    # ─── Main entry point ─────────────────────────────────────────────────────
    async def run(
        self,
        query: str,
        history: Optional[List[Dict]] = None,
        use_rag: bool = True,
    ) -> Dict:
        """
        Execute the RAG pipeline for a single user query.

        Parameters
        ----------
        query   : The user's question.
        history : List of previous turns [{"role": ..., "content": ...}].
        use_rag : If False, answer from LLM knowledge only (no retrieval).

        Returns
        -------
        {
          "response": str,
          "sources":  List[dict],
          "confidence_score": float,
          "tokens_used": int,
          "response_time_ms": int,
          "follow_up_questions": List[str],
        }
        """
        t0 = time.perf_counter()
        history = history or []

        # Step 1 — Retrieve relevant chunks
        sources: List[Dict] = []
        context_text = ""
        if use_rag:
            sources = self._retriever.search(
                query=query,
                top_k=settings.TOP_K_RESULTS,
            )
            context_text = self._format_context(sources)

        # Step 2 — Build messages list
        messages = self._build_messages(
            query=query,
            context=context_text,
            history=history[-MEMORY_WINDOW * 2 :],
        )

        # Step 3 — Call LLM
        try:
            ai_response = await self._llm.ainvoke(messages)
            response_text = ai_response.content
            token_usage = getattr(ai_response, "usage_metadata", {}) or {}
            tokens_used = token_usage.get("total_tokens", 0)
        except Exception as exc:
            logger.error(f"LLM call failed: {exc}")
            raise

        # Step 4 — Post-process
        response_time_ms = int((time.perf_counter() - t0) * 1000)
        confidence = self._calc_confidence(sources)
        follow_ups = self._extract_follow_ups(response_text)
        response_text = self._clean_response(response_text)

        logger.info(
            f"RAG pipeline: {response_time_ms}ms | {len(sources)} sources | "
            f"confidence={confidence:.2f} | tokens={tokens_used}"
        )

        return {
            "response": response_text,
            "sources": self._format_sources(sources),
            "confidence_score": confidence,
            "tokens_used": tokens_used,
            "response_time_ms": response_time_ms,
            "follow_up_questions": follow_ups,
        }

    async def stream(
        self,
        query: str,
        history: Optional[List[Dict]] = None,
        use_rag: bool = True,
    ) -> AsyncGenerator[str, None]:
        """Streaming variant — yields partial tokens for real-time display."""
        history = history or []
        sources = []
        if use_rag:
            sources = self._retriever.search(query=query, top_k=settings.TOP_K_RESULTS)

        messages = self._build_messages(
            query=query,
            context=self._format_context(sources),
            history=history[-MEMORY_WINDOW * 2 :],
        )

        async for chunk in self._llm.astream(messages):
            if chunk.content:
                yield chunk.content

    # ─── Private helpers ──────────────────────────────────────────────────────
    def _format_context(self, sources: List[Dict]) -> str:
        """Format retrieved chunks into a numbered context block."""
        if not sources:
            return ""
        parts = []
        for i, src in enumerate(sources[: settings.MAX_CONTEXT_DOCS], 1):
            filename = src["metadata"].get("filename", "Unknown")
            parts.append(f"[Source {i} — {filename}]\n{src['content']}")
        return "\n\n---\n\n".join(parts)

    def _build_messages(
        self,
        query: str,
        context: str,
        history: List[Dict],
    ) -> List:
        """Construct the full messages list for the LLM."""
        messages = [SystemMessage(content=SYSTEM_PROMPT)]

        # Conversation history (trimmed to window)
        for turn in history:
            role = turn.get("role", "user")
            content = turn.get("content", "")
            if role == "user":
                messages.append(HumanMessage(content=content))
            elif role == "assistant":
                messages.append(AIMessage(content=content))

        # Current user question with context
        if context:
            user_content = CHAT_WITH_CONTEXT_TEMPLATE.format(
                context=context, question=query
            )
        else:
            user_content = CHAT_WITHOUT_CONTEXT_TEMPLATE.format(question=query)

        messages.append(HumanMessage(content=user_content))
        return messages

    def _calc_confidence(self, sources: List[Dict]) -> float:
        """Derive a 0-1 confidence score from retrieval similarity scores."""
        if not sources:
            return 0.5   # LLM-only, moderate confidence
        scores = [s["similarity_score"] for s in sources[: settings.MAX_CONTEXT_DOCS]]
        return round(sum(scores) / len(scores), 4)

    def _format_sources(self, sources: List[Dict]) -> List[Dict]:
        """Convert raw retriever hits to the schema expected by the API."""
        result = []
        for src in sources[: settings.MAX_CONTEXT_DOCS]:
            meta = src.get("metadata", {})
            result.append(
                {
                    "document_id": meta.get("document_id", ""),
                    "filename": meta.get("filename", ""),
                    "content_snippet": src["content"][:300],
                    "similarity_score": src["similarity_score"],
                    "page_number": meta.get("page_number"),
                    "chunk_index": int(meta.get("chunk_index", 0)),
                }
            )
        return result

    def _extract_follow_ups(self, text: str) -> List[str]:
        """
        Parse suggested follow-up questions from the LLM response.

        The prompt instructs the model to append 2-3 follow-up questions
        in a specific marker block.  We extract and strip them from the
        main response text.
        """
        import re

        pattern = r"\[FOLLOW-UPS\](.*?)\[/FOLLOW-UPS\]"
        match = re.search(pattern, text, re.DOTALL)
        if not match:
            return []
        raw = match.group(1).strip()
        questions = [q.strip("- •1234567890. ").strip() for q in raw.splitlines() if q.strip()]
        return questions[:3]

    def _clean_response(self, text: str) -> str:
        """Remove the follow-up block marker from the final response."""
        import re

        return re.sub(r"\[FOLLOW-UPS\].*?\[/FOLLOW-UPS\]", "", text, flags=re.DOTALL).strip()
