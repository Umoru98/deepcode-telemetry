"""
Analysis pipeline orchestrator.

Coordinates GitHub ingestion → parsing → feature extraction → streaming.
Runs as an async generator yielding SSE event dicts — nothing is buffered
in memory beyond the current file being processed.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, AsyncGenerator

from app.config import settings
from app.github.client import GitHubClient
from app.github.exceptions import (
    FileTooLargeError,
    GitHubAPIError,
    RateLimitExceededError,
    TooManyFilesError,
)
from app.github.utils import parse_repo_url
from app.graph.repository_graph import RepositoryGraph
from app.parsing.engine import get_parser_engine
from app.streaming import emitter

logger = logging.getLogger(__name__)


def _language_for_path(path: str) -> str | None:
    """Map file extension to tree-sitter language key."""
    if path.endswith(".py"):
        return "python"
    if path.endswith(".ts"):
        return "typescript"
    return None


async def run_analysis(
    repo_url: str,
    branch: str = "main",
    github_token: str | None = None,
) -> AsyncGenerator[dict[str, str], None]:
    """Execute the full analysis pipeline, yielding SSE event dicts.

    This is the single entry point consumed by both the /analyze (SSE)
    and /analyze-json (batch) endpoints.
    """
    # ── Step 0: Validate URL ─────────────────────────────────────────
    try:
        owner, repo = parse_repo_url(repo_url)
    except ValueError as exc:
        yield emitter.error_event("invalid_repo_url", str(exc))
        return

    yield emitter.analysis_started(repo=f"{owner}/{repo}", branch=branch)

    # ── Step 1: GitHub client + fetch tree ───────────────────────────
    async with GitHubClient(token=github_token) as gh:
        try:
            entries = await asyncio.wait_for(
                gh.fetch_tree(owner, repo, branch),
                timeout=settings.global_timeout_seconds,
            )
        except RateLimitExceededError as exc:
            yield emitter.error_event("github_rate_limit_exceeded", str(exc))
            return
        except TooManyFilesError as exc:
            yield emitter.error_event("too_many_files", str(exc))
            return
        except GitHubAPIError as exc:
            yield emitter.error_event("github_api_error", str(exc))
            return
        except asyncio.TimeoutError:
            yield emitter.error_event("timeout", "Tree fetch timed out")
            return

        yield emitter.tree_fetched(
            file_count=len(entries),
            rate_remaining=gh.rate_info.remaining,
        )

        # ── Step 2: Process files ────────────────────────────────────
        parser = get_parser_engine()
        graph = RepositoryGraph()
        start_time = time.monotonic()
        processed = 0

        async for entry, source in gh.stream_files(owner, repo, entries):
            # Global timeout check
            elapsed = time.monotonic() - start_time
            if elapsed > settings.global_timeout_seconds:
                yield emitter.error_event("timeout", f"Global timeout after {elapsed:.0f}s")
                break

            yield emitter.file_streamed(path=entry.path, size=len(source))

            # ── Parse ────────────────────────────────────────────────
            lang = _language_for_path(entry.path)
            if lang is None:
                continue

            try:
                result = parser.parse(source, lang)
            except Exception as exc:
                logger.warning("Parse error for %s: %s", entry.path, exc)
                yield emitter.error_event("parse_error", f"{entry.path}: {exc}")
                continue

            yield emitter.file_parsed(
                path=entry.path,
                functions=len(result.functions),
                classes=len(result.classes),
            )

            # ── Feature extraction ───────────────────────────────────
            try:
                anomalies = graph.add_file(entry.path, result)
            except MemoryError as exc:
                yield emitter.error_event("memory_limit", str(exc))
                break

            nodes_added = len(result.functions)
            health = graph.compute_health_index()

            yield emitter.feature_extracted(
                path=entry.path,
                nodes_added=nodes_added,
                health_index=health,
            )

            if anomalies:
                yield emitter.anomaly_detected(anomalies)

            yield emitter.score_updated(
                health_index=health,
                total_nodes=len(graph._nodes),
            )

            # ── Memory discipline: discard source immediately ────────
            del source
            del result
            processed += 1

    # ── Step 3: Post-processing ──────────────────────────────────────
    graph.resolve_edges()
    graph.compute_coupling()

    graph_data = graph.to_data()

    summary = {
        "repo": f"{owner}/{repo}",
        "branch": branch,
        "total_files": len(graph.files),
        "total_nodes": len(graph._nodes),
        "total_edges": len(graph._edges),
        "health_index": graph.compute_health_index(),
        "files_processed": processed,
    }

    yield emitter.analysis_complete(summary)

    # Stash graph data for the JSON endpoint
    # (We attach it as a special attribute on the generator — consumed by routes)
    run_analysis._last_graph_data = graph_data  # type: ignore[attr-defined]
    run_analysis._last_summary = summary        # type: ignore[attr-defined]


async def run_analysis_json(
    repo_url: str,
    branch: str = "main",
    github_token: str | None = None,
) -> dict[str, Any]:
    """Run the full pipeline and return a single JSON summary.

    Consumes the SSE generator internally — no events are streamed.
    """
    events: list[dict[str, str]] = []
    graph_data = None

    async for event in run_analysis(repo_url, branch, github_token):
        events.append(event)

    # Grab the stashed graph data
    graph_data = getattr(run_analysis, "_last_graph_data", None)
    summary = getattr(run_analysis, "_last_summary", {})

    result: dict[str, Any] = {
        "repo": summary.get("repo", ""),
        "branch": summary.get("branch", branch),
        "total_files": summary.get("total_files", 0),
        "total_nodes": summary.get("total_nodes", 0),
        "total_edges": summary.get("total_edges", 0),
        "health_index": summary.get("health_index", 0.0),
        "errors": [],
    }

    if graph_data is not None:
        result["graph"] = graph_data.model_dump()
    else:
        result["graph"] = {}

    # Collect errors from events
    import json as _json
    for ev in events:
        if ev.get("event") == "error":
            try:
                payload = _json.loads(ev.get("data", "{}"))
                result["errors"].append(payload)
            except Exception:
                result["errors"].append({"reason": "unknown"})

    # Clean up stashed references
    run_analysis._last_graph_data = None  # type: ignore[attr-defined]
    run_analysis._last_summary = None     # type: ignore[attr-defined]

    return result
