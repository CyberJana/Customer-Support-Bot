"""
tests/test_api.py — Integration tests for the FastAPI endpoints.

Run with:
    pytest tests/ -v --cov=. --cov-report=term-missing
"""

import pytest
from httpx import AsyncClient, ASGITransport

# Override DB to an in-memory SQLite for tests
import os
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_db.db"
os.environ["OPENAI_API_KEY"] = "test-key"
os.environ["CHROMA_PERSIST_DIR"] = "./test_chroma"

from main import app
from database.database import init_db


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="session", autouse=True)
async def setup_db():
    await init_db()
    yield
    # Cleanup
    import shutil
    for path in ["./test_db.db", "./test_chroma"]:
        if os.path.exists(path):
            if os.path.isdir(path):
                shutil.rmtree(path)
            else:
                os.remove(path)


@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest.fixture
async def admin_token(client):
    """Return a JWT token for the default admin user."""
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "admin", "password": "admin123"},
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]


# ─── Health check ─────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


# ─── Auth ─────────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_register_and_login(client):
    # Register
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "testuser1",
            "email": "test1@example.com",
            "password": "test1234",
        },
    )
    assert resp.status_code == 201
    user = resp.json()
    assert user["username"] == "testuser1"
    assert user["role"] == "user"

    # Login
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "testuser1", "password": "test1234"},
    )
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.anyio
async def test_duplicate_register(client):
    for _ in range(2):
        await client.post(
            "/api/v1/auth/register",
            json={
                "username": "dupuser",
                "email": "dup@example.com",
                "password": "test1234",
            },
        )
    # Second registration should fail
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "dupuser",
            "email": "dup@example.com",
            "password": "test1234",
        },
    )
    assert resp.status_code == 409


@pytest.mark.anyio
async def test_invalid_login(client):
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "nobody", "password": "wrong"},
    )
    assert resp.status_code == 401


@pytest.mark.anyio
async def test_get_me(client, admin_token):
    resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["username"] == "admin"


# ─── FAQ ──────────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_list_faqs(client):
    resp = await client.get("/api/v1/faq/")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.anyio
async def test_create_faq(client, admin_token):
    resp = await client.post(
        "/api/v1/faq/",
        json={
            "question": "What is the shipping time for standard orders?",
            "answer": "Standard shipping typically takes 5-7 business days.",
            "category": "Shipping",
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 201
    faq = resp.json()
    assert "id" in faq
    return faq["id"]


@pytest.mark.anyio
async def test_search_faq(client):
    resp = await client.get("/api/v1/faq/search?query=shipping")
    assert resp.status_code == 200


# ─── Documents ────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_list_documents_requires_auth(client):
    resp = await client.get("/api/v1/documents/")
    assert resp.status_code == 401


@pytest.mark.anyio
async def test_upload_txt_document(client, admin_token):
    content = b"This is a test document about our return policy. Returns are accepted within 30 days."
    resp = await client.post(
        "/api/v1/documents/upload",
        files={"file": ("test_doc.txt", content, "text/plain")},
        data={"description": "Test document", "category": "Policy"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 201
    doc = resp.json()
    assert doc["original_name"] == "test_doc.txt"
    assert doc["is_indexed"] is True


# ─── Vector retrieval ─────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_document_search(client, admin_token):
    resp = await client.get(
        "/api/v1/documents/search",
        params={"query": "return policy", "top_k": 3},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "results" in data


# ─── Analytics ────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_analytics_summary(client, admin_token):
    resp = await client.get(
        "/api/v1/analytics/summary",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    summary = resp.json()
    assert "total_conversations" in summary
    assert "daily_stats" in summary
