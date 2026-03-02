"""
SSE event emitter — wraps sse-starlette for structured event streaming.
"""

from __future__ import annotations

import json
from typing import Any

from app.models.schemas import SSEEvent, SSEEventType


def make_event(event_type: SSEEventType, payload: dict[str, Any] | None = None) -> SSEEvent:
    """Create a structured SSE event."""
    return SSEEvent(type=event_type, payload=payload or {})


def serialise_event(event: SSEEvent) -> dict[str, str]:
    """Convert SSEEvent to the dict format expected by sse-starlette's ServerSentEvent.

    Returns {"event": "<type>", "data": "<json payload>"}
    """
    return {
        "event": event.type.value,
        "data": json.dumps(event.payload, default=str),
    }


# ── Convenience constructors ─────────────────────────────────────────

def analysis_started(repo: str, branch: str) -> dict[str, str]:
    return serialise_event(make_event(
        SSEEventType.ANALYSIS_STARTED,
        {"repo": repo, "branch": branch},
    ))


def tree_fetched(file_count: int, rate_remaining: int) -> dict[str, str]:
    return serialise_event(make_event(
        SSEEventType.TREE_FETCHED,
        {"file_count": file_count, "rate_limit_remaining": rate_remaining},
    ))


def file_streamed(path: str, size: int) -> dict[str, str]:
    return serialise_event(make_event(
        SSEEventType.FILE_STREAMED,
        {"path": path, "size": size},
    ))


def file_parsed(path: str, functions: int, classes: int) -> dict[str, str]:
    return serialise_event(make_event(
        SSEEventType.FILE_PARSED,
        {"path": path, "functions": functions, "classes": classes},
    ))


def feature_extracted(path: str, nodes_added: int, health_index: float) -> dict[str, str]:
    return serialise_event(make_event(
        SSEEventType.FEATURE_EXTRACTED,
        {"path": path, "nodes_added": nodes_added, "health_index": health_index},
    ))


def anomaly_detected(anomalies: list[dict[str, Any]]) -> dict[str, str]:
    return serialise_event(make_event(
        SSEEventType.ANOMALY_DETECTED,
        {"anomalies": anomalies},
    ))


def score_updated(health_index: float, total_nodes: int) -> dict[str, str]:
    return serialise_event(make_event(
        SSEEventType.SCORE_UPDATED,
        {"health_index": health_index, "total_nodes": total_nodes},
    ))


def analysis_complete(summary: dict[str, Any]) -> dict[str, str]:
    return serialise_event(make_event(
        SSEEventType.ANALYSIS_COMPLETE,
        summary,
    ))


def error_event(reason: str, detail: str = "") -> dict[str, str]:
    return serialise_event(make_event(
        SSEEventType.ERROR,
        {"reason": reason, "detail": detail},
    ))
