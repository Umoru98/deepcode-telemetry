"""Utilities for GitHub URL handling."""

from __future__ import annotations

import re


_GITHUB_URL_RE = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/(?P<owner>[^/]+)/(?P<repo>[^/\s#?]+)"
)


def parse_repo_url(url: str) -> tuple[str, str]:
    """Extract (owner, repo) from a GitHub URL.

    Supports:
        https://github.com/owner/repo
        https://github.com/owner/repo.git
        https://github.com/owner/repo/tree/branch
        github.com/owner/repo
    """
    match = _GITHUB_URL_RE.match(url.strip())
    if not match:
        raise ValueError(f"Invalid GitHub repository URL: {url}")
    owner = match.group("owner")
    repo = match.group("repo").removesuffix(".git")
    return owner, repo
