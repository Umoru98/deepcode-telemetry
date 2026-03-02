"""Custom exceptions for the GitHub ingestion layer."""

from __future__ import annotations


class GitHubAPIError(Exception):
    """Generic GitHub API failure."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        self.status_code = status_code
        super().__init__(message)


class RateLimitExceededError(GitHubAPIError):
    """Raised when remaining rate-limit drops below safety threshold."""

    def __init__(self, remaining: int, reset_at: int) -> None:
        self.remaining = remaining
        self.reset_at = reset_at
        super().__init__(
            f"GitHub rate limit nearly exhausted: {remaining} remaining, "
            f"resets at {reset_at}",
            status_code=403,
        )


class FileTooLargeError(GitHubAPIError):
    """Raised when a single blob exceeds the size cap."""

    def __init__(self, path: str, size: int, limit: int) -> None:
        super().__init__(
            f"File '{path}' is {size:,} bytes (limit: {limit:,})",
            status_code=None,
        )


class TooManyFilesError(GitHubAPIError):
    """Raised when the repository contains more qualifying files than allowed."""

    def __init__(self, count: int, limit: int) -> None:
        super().__init__(
            f"Repository contains {count} qualifying files (limit: {limit})",
            status_code=None,
        )
