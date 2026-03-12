"""
=============================================================================
Real-Time Product Search and Live Price Tracking System
=============================================================================
Module  : main.py
Purpose : FastAPI application entry point.
=============================================================================
"""

import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import search, history, health
from app.utils.logger import setup_logger
from app.storage.database import init_db
from app.analytics.ml_ranker import ProductRanker
from app.services.scheduler import start_scheduler

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logger = setup_logger("main")

# ---------------------------------------------------------------------------
# Path Resolution
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

# ---------------------------------------------------------------------------
# ML Model Instance
# ---------------------------------------------------------------------------
ml_ranker = ProductRanker()

# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info("🚀 Starting Real-Time Price Tracking System...")

    # Initialize database
    init_db()
    logger.info("✅ Database initialized successfully.")

    # Train ML model using historical database data
    try:
        logger.info("🤖 Training Machine Learning model...")
        ml_ranker.train_model()
        logger.info("✅ ML model training completed.")
    except Exception as e:
        logger.warning(f"⚠ ML model training skipped: {e}")

    yield

    logger.info("🛑 Shutting down server.")

# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Real-Time Product Search & Price Tracker",
    description="Live scraping and analytics system for Amazon India prices",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # dev only
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Static Files
# ---------------------------------------------------------------------------
app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static",
)

# ---------------------------------------------------------------------------
# Serve Frontend
# ---------------------------------------------------------------------------
@app.get("/", include_in_schema=False)
async def serve_frontend():
    return FileResponse(FRONTEND_DIR / "index.html")

# ---------------------------------------------------------------------------
# Request Timing Middleware
# ---------------------------------------------------------------------------
@app.middleware("http")
async def timing_middleware(request: Request, call_next):

    start = time.time()

    response = await call_next(request)

    duration = round((time.time() - start) * 1000, 2)

    response.headers["X-Process-Time-ms"] = str(duration)

    logger.info(
        f"[{request.method}] {request.url.path} "
        f"→ {response.status_code} ({duration}ms)"
    )

    return response

# ---------------------------------------------------------------------------
# Global Exception Handler
# ---------------------------------------------------------------------------
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):

    logger.error(f"Unhandled error on {request.url.path}: {exc}", exc_info=True)

    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": "Internal server error",
            "detail": str(exc),
        },
    )

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(health.router, prefix="/api/v1", tags=["Health"])
app.include_router(search.router, prefix="/api/v1", tags=["Search"])
app.include_router(history.router, prefix="/api/v1", tags=["Price History"])