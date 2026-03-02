"""
Authenticated, rate-aware, zero-disk GitHub REST API client.

All file content is fetched via the Blobs API, decoded from base64
in-memory, and immediately handed to the parser.  Nothing touches disk.
"""

from __future__ import annotations

import asyncio
import base64
import logging
from dataclasses import dataclass
from typing import AsyncGenerator

import httpx

from app.config import settings
from app.github.exceptions import (
    FileTooLargeError,
    GitHubAPIError,
    RateLimitExceededError,
    TooManyFilesError,
)

logger = logging.getLogger(__name__)

_GITHUB_API = "https://api.github.com"
_VALID_EXTENSIONS = {".py", ".ts"}


@dataclass(frozen=True)
class TreeEntry:
    """A single file entry from the recursive tree listing."""
    path: str
    sha: str
    size: int


@dataclass
class RateLimitInfo:
    """Snapshot of GitHub's rate-limit headers."""
    remaining: int = 999
    reset_at: int = 0
    limit: int = 60


class GitHubClient:
    """Async, rate-aware GitHub REST client with bounded concurrency."""

    def __init__(self, token: str | None = None) -> None:
        effective_token = token or settings.github_token
        headers: dict[str, str] = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if effective_token:
            headers["Authorization"] = f"Bearer {effective_token}"

        self._client = httpx.AsyncClient(
            base_url=_GITHUB_API,
            headers=headers,
            timeout=httpx.Timeout(settings.per_request_timeout_seconds),
        )
        self._semaphore = asyncio.Semaphore(settings.max_concurrency)
        self._rate = RateLimitInfo()

    # ── Lifecycle ────────────────────────────────────────────────────

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "GitHubClient":
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

    # ── Rate-limit bookkeeping ───────────────────────────────────────

    def _inspect_rate_limit(self, response: httpx.Response) -> None:
        """Read rate-limit headers and abort if near exhaustion."""
        remaining = response.headers.get("X-RateLimit-Remaining")
        reset_at = response.headers.get("X-RateLimit-Reset")
        limit = response.headers.get("X-RateLimit-Limit")

        if remaining is not None:
            self._rate.remaining = int(remaining)
        if reset_at is not None:
            self._rate.reset_at = int(reset_at)
        if limit is not None:
            self._rate.limit = int(limit)

        if self._rate.remaining < settings.rate_limit_safety_threshold:
            raise RateLimitExceededError(
                remaining=self._rate.remaining,
                reset_at=self._rate.reset_at,
            )

    @property
    def rate_info(self) -> RateLimitInfo:
        return self._rate

    # ── Core request wrapper ─────────────────────────────────────────

    async def _get(self, path: str) -> httpx.Response:
        """Semaphore-bounded GET with rate-limit inspection."""
        async with self._semaphore:
            response = await self._client.get(path)
            self._inspect_rate_limit(response)

            if response.status_code == 403:
                raise RateLimitExceededError(
                    remaining=self._rate.remaining,
                    reset_at=self._rate.reset_at,
                )
            if response.status_code == 404:
                raise GitHubAPIError(
                    f"Resource not found: {path}", status_code=404
                )
            if response.status_code >= 400:
                raise GitHubAPIError(
                    f"GitHub API error {response.status_code}: {response.text[:200]}",
                    status_code=response.status_code,
                )
            return response

    # ── Public API ───────────────────────────────────────────────────

    async def fetch_tree(
        self, owner: str, repo: str, branch: str = "main"
    ) -> list[TreeEntry]:
        """Fetch the recursive tree and return only .py/.ts entries."""
        resp = await self._get(
            f"/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"
        )
        data = resp.json()
        tree = data.get("tree", [])

        entries: list[TreeEntry] = []
        for item in tree:
            if item.get("type") != "blob":
                continue
            path: str = item["path"]
            if not any(path.endswith(ext) for ext in _VALID_EXTENSIONS):
                continue
            entries.append(
                TreeEntry(
                    path=path,
                    sha=item["sha"],
                    size=item.get("size", 0),
                )
            )

        if len(entries) > settings.max_file_count:
            raise TooManyFilesError(len(entries), settings.max_file_count)

        return entries

    async def fetch_blob(
        self, owner: str, repo: str, entry: TreeEntry
    ) -> str:
        """Fetch a single blob, decode base64 in-memory, return source text."""
        if entry.size > settings.max_file_size_bytes:
            raise FileTooLargeError(
                entry.path, entry.size, settings.max_file_size_bytes
            )

        resp = await self._get(f"/repos/{owner}/{repo}/git/blobs/{entry.sha}")
        data = resp.json()

        encoding = data.get("encoding", "")
        content = data.get("content", "")

        if encoding == "base64":
            decoded = base64.b64decode(content).decode("utf-8", errors="replace")
        else:
            decoded = content

        # Enforce size after decode (base64 inflates size)
        if len(decoded.encode("utf-8")) > settings.max_file_size_bytes:
            raise FileTooLargeError(
                entry.path,
                len(decoded.encode("utf-8")),
                settings.max_file_size_bytes,
            )

        return decoded

    async def stream_files(
        self, owner: str, repo: str, entries: list[TreeEntry]
    ) -> AsyncGenerator[tuple[TreeEntry, str], None]:
        """Yield (entry, source) pairs with bounded concurrency.

        Each file body is fetched, decoded, yielded, and then eligible
        for garbage collection — nothing accumulates.
        """
        for entry in entries:
            try:
                source = await self.fetch_blob(owner, repo, entry)
                yield entry, source
            except FileTooLargeError as exc:
                logger.warning("Skipping oversized file: %s", exc)
                continue
