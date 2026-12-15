"""Domain exceptions for GitTrend."""


class GitTrendError(Exception):
    """Base exception for all domain errors in GitTrend."""


class RateLimitError(GitTrendError):
    """Raised when the GitHub API rejects a request due to rate limiting."""

    def __init__(self, message: str, *, reset_at: str | None = None) -> None:
        super().__init__(message)
        self.reset_at = reset_at


class NetworkError(GitTrendError):
    """Raised when contacting the GitHub API fails due to network or timeout errors."""


class ApiError(GitTrendError):
    """Raised when the GitHub API returns an unexpected HTTP status or invalid payload."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
