"""
Application configuration — all tunables for the telemetry engine.
Reads GITHUB_TOKEN from environment. All limits are designed for
Render Free Tier (~512MB RAM, ephemeral filesystem).
"""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Immutable application settings loaded once at startup."""

    # ── GitHub Authentication ────────────────────────────────────────
    github_token: str | None = None

    # ── File Safeguards ──────────────────────────────────────────────
    max_file_size_bytes: int = 1_048_576        # 1 MB
    max_file_count: int = 500
    max_total_loc: int = 200_000

    # ── Concurrency ──────────────────────────────────────────────────
    max_concurrency: int = 5

    # ── Rate-Limit Safety ────────────────────────────────────────────
    rate_limit_safety_threshold: int = 10

    # ── Timeouts ─────────────────────────────────────────────────────
    global_timeout_seconds: int = 300
    per_request_timeout_seconds: int = 30

    # ── Memory Safety ────────────────────────────────────────────────
    max_graph_nodes: int = 10_000
    max_cumulative_feature_bytes: int = 50_000_000  # ~50 MB

    model_config = {"env_prefix": "", "case_sensitive": False}


settings = Settings()
