"""GitHub REST API client and date-window calculation."""

from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime

import httpx

from trending_repos import __version__
from trending_repos.exceptions import ApiError, NetworkError, RateLimitError
from trending_repos.models import Duration, Repository

GITHUB_SEARCH_URL = "https://api.github.com/search/repositories"
GITHUB_API_VERSION = "2022-11-28"
DEFAULT_TIMEOUT = httpx.Timeout(timeout=10.0, connect=5.0, read=10.0)
DURATION_OFFSETS: dict[Duration, int] = {
    Duration.DAY: 1,
    Duration.WEEK: 7,
    Duration.MONTH: 30,
    Duration.YEAR: 365,
}


def compute_cutoff_date(duration: Duration, *, today: date | None = None) -> date:
    """Compute the UTC cutoff date corresponding to the given duration window."""
    reference_date = today if today is not None else datetime.now(UTC).date()
    return reference_date - timedelta(days=DURATION_OFFSETS[duration])


def build_headers() -> dict[str, str]:
    """Build standard GitHub REST API request headers."""
    return {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": GITHUB_API_VERSION,
        "User-Agent": f"trending-repos-cli/{__version__}",
    }


def _extract_error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        payload = None

    if isinstance(payload, dict):
        message = payload.get("message")
        if isinstance(message, str) and message.strip():
            return message.strip().rstrip(".")

    text = response.text.strip()
    if text:
        first_line = text.splitlines()[0].strip()
        if len(first_line) > 200:
            first_line = f"{first_line[:197]}..."
        return first_line.rstrip(".")

    return (response.reason_phrase or "Unexpected error").strip().rstrip(".")


def _is_rate_limit_response(response: httpx.Response) -> bool:
    if response.status_code == 429:
        return True
    if response.status_code == 403:
        if response.headers.get("X-RateLimit-Remaining", "").strip() == "0":
            return True
        if "rate limit" in _extract_error_message(response).lower():
            return True
    return False


def _parse_reset_time(response: httpx.Response) -> str | None:
    reset_epoch = response.headers.get("X-RateLimit-Reset")
    if reset_epoch is not None:
        try:
            timestamp = float(reset_epoch.strip())
            reset_dt = datetime.fromtimestamp(timestamp, tz=UTC)
            return reset_dt.strftime("%H:%M:%S UTC")
        except (ValueError, OverflowError, OSError):
            pass

    retry_after = response.headers.get("Retry-After")
    if retry_after is not None:
        raw = retry_after.strip()
        try:
            seconds = float(raw)
            reset_dt = datetime.now(UTC) + timedelta(seconds=max(0.0, seconds))
            return reset_dt.strftime("%H:%M:%S UTC")
        except (ValueError, OverflowError):
            try:
                parsed_dt = parsedate_to_datetime(raw)
                if parsed_dt.tzinfo is None:
                    parsed_dt = parsed_dt.replace(tzinfo=UTC)
                return parsed_dt.astimezone(UTC).strftime("%H:%M:%S UTC")
            except (TypeError, ValueError):
                pass

    return None


def _parse_repositories(response: httpx.Response, limit: int) -> list[Repository]:
    try:
        payload = response.json()
    except ValueError as exc:
        raise ApiError(
            "Failed to parse response from GitHub API.",
            status_code=response.status_code,
        ) from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise ApiError(
            "Failed to parse response from GitHub API.",
            status_code=response.status_code,
        )

    repositories: list[Repository] = []
    for item in payload["items"]:
        if not isinstance(item, dict):
            raise ApiError(
                "Failed to parse response from GitHub API.",
                status_code=response.status_code,
            )

        full_name = item.get("full_name")
        stars = item.get("stargazers_count")
        url = item.get("html_url")
        created_at = item.get("created_at")
        description = item.get("description")
        language = item.get("language")

        if (
            not isinstance(full_name, str)
            or not full_name
            or isinstance(stars, bool)
            or not isinstance(stars, int)
            or stars < 0
            or not isinstance(url, str)
            or not url
            or not isinstance(created_at, str)
            or not created_at
            or (description is not None and not isinstance(description, str))
            or (language is not None and not isinstance(language, str))
        ):
            raise ApiError(
                "Failed to parse response from GitHub API.",
                status_code=response.status_code,
            )

        repositories.append(
            Repository(
                full_name=full_name,
                description=description,
                stars=stars,
                language=language,
                url=url,
                created_at=created_at,
            )
        )

    repositories.sort(key=lambda repo: repo.stars, reverse=True)
    return repositories[:limit]


def fetch_trending(
    duration: Duration = Duration.WEEK,
    limit: int = 10,
    *,
    today: date | None = None,
) -> list[Repository]:
    """Fetch trending public GitHub repositories for the given duration and limit."""
    if not isinstance(duration, Duration):
        duration = Duration(duration)
    if isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer between 1 and 100.")

    cutoff = compute_cutoff_date(duration, today=today)
    params: dict[str, str | int] = {
        "q": f"created:>{cutoff.isoformat()}",
        "sort": "stars",
        "order": "desc",
        "per_page": limit,
    }

    try:
        response = httpx.get(
            GITHUB_SEARCH_URL,
            params=params,
            headers=build_headers(),
            timeout=DEFAULT_TIMEOUT,
        )
    except httpx.RequestError as exc:
        reason = str(exc).strip().rstrip(".") or type(exc).__name__
        raise NetworkError(f"Network error while contacting GitHub API: {reason}.") from exc

    if response.status_code == 200:
        return _parse_repositories(response, limit=limit)

    if _is_rate_limit_response(response):
        reset_at = _parse_reset_time(response)
        if reset_at is not None:
            raise RateLimitError(
                f"GitHub API rate limit exceeded. Try again after {reset_at}.",
                reset_at=reset_at,
            )
        raise RateLimitError("GitHub API rate limit exceeded. Try again later.")

    message = _extract_error_message(response)
    raise ApiError(
        f"GitHub API returned status {response.status_code}: {message}.",
        status_code=response.status_code,
    )
