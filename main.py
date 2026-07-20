"""
main.py — FastAPI application entrypoint.

Start with:
    uvicorn main:app --reload --host 0.0.0.0 --port 8000

Interactive API docs:
    http://localhost:8000/docs      (Swagger UI)
    http://localhost:8000/redoc     (ReDoc)
"""

import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from config import settings
from database.database import init_db
from routers import analytics, auth, chat, documents, faq
from utils.logger import get_logger, setup_logging

# ─── Bootstrap logging ────────────────────────────────────────────────────────
setup_logging()
logger = get_logger(__name__)

# ─── Ensure required directories exist ───────────────────────────────────────
for directory in [settings.UPLOAD_DIR, "./logs", "./data", settings.CHROMA_PERSIST_DIR]:
    os.makedirs(directory, exist_ok=True)


# ─── Application lifespan (startup / shutdown) ────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise the database and warm up the embedding model on startup."""
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION} …")

    await init_db()
    logger.info("Database initialised.")

    # Warm up embedding model (avoids first-request latency)
    from rag.embedder import get_embedding_service
    try:
        svc = get_embedding_service()
        _ = svc.embed_query("warmup")
        logger.info("Embedding model warmed up.")
    except Exception as exc:
        logger.warning(f"Embedding warmup failed (non-fatal): {exc}")

    logger.info("Application ready.")
    yield

    logger.info("Shutting down …")


# ─── FastAPI app ──────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# ─── Middleware ───────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Attach X-Process-Time header to every response."""
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    response.headers["X-Process-Time"] = f"{elapsed_ms}ms"
    return response


# ─── Global exception handler ─────────────────────────────────────────────────
@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.url}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal server error occurred. Please try again later."},
    )


# ─── Static files ─────────────────────────────────────────────────────────────
if os.path.exists("./static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")


# ─── API Routers ──────────────────────────────────────────────────────────────
PREFIX = settings.API_PREFIX

app.include_router(auth.router, prefix=PREFIX)
app.include_router(chat.router, prefix=PREFIX)
app.include_router(documents.router, prefix=PREFIX)
app.include_router(faq.router, prefix=PREFIX)
app.include_router(analytics.router, prefix=PREFIX)


# ─── Health check ─────────────────────────────────────────────────────────────
@app.get("/health", tags=["Health"])
async def health_check():
    """Returns 200 OK when the API is running."""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
    }


@app.get("/", tags=["Root"])
async def root():
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "docs": "/docs",
        "health": "/health",
    }


# ─── Dev entrypoint ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )
