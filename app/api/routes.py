"""
API routes for the telemetry engine.

POST /analyze       → SSE streaming session
POST /analyze-json  → Non-streaming summary JSON
GET  /health        → Lightweight status check
"""

from __future__ import annotations

import logging
from typing import AsyncGenerator

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from sse_starlette.sse import EventSourceResponse

from app.models.schemas import AnalyzeRequest
from app.pipeline.orchestrator import run_analysis, run_analysis_json

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Health Check ─────────────────────────────────────────────────────

@router.get("/health")
async def health() -> dict:
    """Lightweight health probe — no external dependencies."""
    return {"status": "ok", "version": "1.0.0", "engine": "deepcode-telemetry"}


# ── SSE Streaming Analysis ──────────────────────────────────────────

@router.post("/analyze")
async def analyze(request: AnalyzeRequest) -> EventSourceResponse:
    """Begin a real-time analysis session over Server-Sent Events.

    Events stream incrementally as files are parsed and features extracted.
    The connection stays open until `analysis_complete` or `error` is sent.
    """
    token = request.github_token.get_secret_value() if request.github_token else None

    async def event_generator() -> AsyncGenerator[dict[str, str], None]:
        try:
            async for event in run_analysis(
                repo_url=request.repo_url,
                branch=request.branch,
                github_token=token,
            ):
                yield event
        except Exception as exc:
            logger.exception("Unhandled pipeline error")
            from app.streaming.emitter import error_event
            yield error_event("internal_error", str(exc))

    return EventSourceResponse(event_generator())


# ── JSON Summary Analysis ───────────────────────────────────────────

@router.post("/analyze-json")
async def analyze_json(request: AnalyzeRequest) -> JSONResponse:
    """Run the full analysis and return a single JSON summary.

    This endpoint buffers all results internally and returns once
    the analysis is complete.  Use /analyze for real-time streaming.
    """
    token = request.github_token.get_secret_value() if request.github_token else None

    try:
        result = await run_analysis_json(
            repo_url=request.repo_url,
            branch=request.branch,
            github_token=token,
        )
        return JSONResponse(content=result)
    except Exception as exc:
        logger.exception("Unhandled pipeline error in /analyze-json")
        raise HTTPException(status_code=500, detail=str(exc))
