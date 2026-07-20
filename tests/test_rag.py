"""
tests/test_rag.py — Unit tests for the RAG pipeline components.
"""

import pytest

from rag.chunker import DocumentChunker
from utils.helpers import clean_text, slugify, truncate_text


# ─── Chunker ──────────────────────────────────────────────────────────────────
def test_chunker_text():
    chunker = DocumentChunker(chunk_size=200, chunk_overlap=20)
    long_text = "This is a sentence about our product. " * 30
    docs = chunker.chunk_text(long_text, document_id="test-001", filename="test.txt")
    assert len(docs) > 1
    for doc in docs:
        assert len(doc.page_content) <= 250  # Slightly above due to overlap
        assert doc.metadata["document_id"] == "test-001"
        assert doc.metadata["filename"] == "test.txt"
        assert "chunk_index" in doc.metadata


def test_chunker_preserves_metadata():
    chunker = DocumentChunker(chunk_size=500, chunk_overlap=50)
    docs = chunker.chunk_text(
        "Short text.",
        document_id="meta-test",
        filename="meta.txt",
        metadata={"category": "Test"},
    )
    assert len(docs) == 1
    assert docs[0].metadata["category"] == "Test"
    assert docs[0].metadata["chunk_total"] == 1


def test_chunker_empty_text():
    chunker = DocumentChunker()
    docs = chunker.chunk_text("   ", document_id="empty", filename="empty.txt")
    # Empty / whitespace-only text should return empty list (after clean_text)
    assert isinstance(docs, list)


# ─── Helpers ──────────────────────────────────────────────────────────────────
def test_clean_text_removes_control_chars():
    dirty = "Hello\x00World\x1f!"
    assert "\x00" not in clean_text(dirty)
    assert "Hello" in clean_text(dirty)


def test_clean_text_normalises_whitespace():
    assert clean_text("  foo   bar  ") == "foo bar"


def test_slugify():
    assert slugify("Hello World!") == "hello-world"
    assert slugify("  Multiple   Spaces  ") == "multiple-spaces"
    assert "-" not in slugify("simple")


def test_truncate_text():
    t = "A" * 300
    result = truncate_text(t, max_length=100)
    assert len(result) == 100
    assert result.endswith("…")


def test_truncate_text_short():
    short = "Hello"
    assert truncate_text(short, max_length=100) == "Hello"


# ─── Security helpers ─────────────────────────────────────────────────────────
def test_password_hash_and_verify():
    from utils.security import hash_password, verify_password

    plain = "SecurePass123"
    hashed = hash_password(plain)
    assert hashed != plain
    assert verify_password(plain, hashed)
    assert not verify_password("WrongPass", hashed)


def test_jwt_encode_decode():
    from utils.security import create_access_token, decode_access_token

    payload = {"sub": "user-123", "username": "testuser", "role": "user"}
    token = create_access_token(payload)
    decoded = decode_access_token(token)
    assert decoded["sub"] == "user-123"
    assert decoded["username"] == "testuser"


def test_jwt_invalid_token():
    from utils.security import decode_access_token

    result = decode_access_token("this.is.not.a.valid.token")
    assert result is None
