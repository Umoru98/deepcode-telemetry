"""
FastAPI application entry point.

Creates the ASGI app, mounts routers, and configures CORS.
Parser initialisation is deferred to the lifespan handler to
keep cold-start times visible in logs.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.parsing.engine import get_parser_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup/shutdown lifecycle handler."""
    logger.info("🚀 Initialising parser engine (precompiled wheels)…")
    try:
        engine = get_parser_engine()
        logger.info(
            "✅ Parser engine ready (Python + TypeScript)"
        )
    except Exception:
        logger.exception("❌ Failed to initialise parser engine")
    yield
    logger.info("👋 Shutting down deepcode-telemetry")


app = FastAPI(
    title="DeepCode Telemetry",
    description=(
        "Zero-Disk, API-Driven, Rate-Aware, Real-Time Software Telemetry "
        "Feature Engineering Engine for Predictive Architecture Modeling."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ─────────────────────────────────────────────────────────────
# CRITICAL FIX: If allow_origins=["*"], allow_credentials MUST be False
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False, 
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Mount router ─────────────────────────────────────────────────────
app.include_router(router)