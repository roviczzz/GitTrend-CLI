"""Unit tests for the GitHub API client and date-window calculation."""

from datetime import UTC, date, datetime, timedelta
import re

import httpx
import pytest
import respx

from trending_repos import __version__
from trending_repos.client import (
    GITHUB_SEARCH_URL,
    build_headers,
    compute_cutoff_date,
    fetch_trending,
)
from trending_repos.exceptions import ApiError, NetworkError, RateLimitError
from trending_repos.models import Duration, Repository


@pytest.mark.parametrize(
    ("duration", "expected_cutoff"),
    [
        (Duration.DAY, date(2026, 12, 13)),
        (Duration.WEEK, date(2026, 12, 7)),
        (Duration.MONTH, date(2026, 11, 14)),
        (Duration.YEAR, date(2025, 12, 14)),
    ],
)
def test_compute_cutoff_date_offsets(duration: Duration, expected_cutoff: date) -> None:
    today = date(2026, 12, 14)
    assert compute_cutoff_date(duration, today=today) == expected_cutoff


def test_compute_cutoff_date_uses_current_utc_date_by_default() -> None:
    expected = datetime.now(UTC).date() - timedelta(days=7)
    assert compute_cutoff_date(Duration.WEEK) == expected


def test_build_headers() -> None:
    headers = build_headers()
    assert headers == {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": f"trending-repos-cli/{__version__}",
    }


@respx.mock
def test_fetch_trending_success_and_null_fields() -> None:
    route = respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "total_count": 2,
                "incomplete_results": False,
                "items": [
                    {
                        "full_name": "octocat/hello-world",
                        "description": "My first repository on GitHub!",
                        "stargazers_count": 2500,
                        "language": "Python",
                        "html_url": "https://github.com/octocat/hello-world",
                        "created_at": "2026-12-10T08:15:00Z",
                    },
                    {
                        "full_name": "octocat/minimal",
                        "description": None,
                        "stargazers_count": 0,
                        "language": None,
                        "html_url": "https://github.com/octocat/minimal",
                        "created_at": "2026-12-11T12:00:00Z",
                    },
                ],
            },
        )
    )

    repos = fetch_trending(Duration.WEEK, limit=10, today=date(2026, 12, 14))

    assert route.called
    request = route.calls.last.request
    assert request.url.params["q"] == "created:>2026-12-07"
    assert request.url.params["sort"] == "stars"
    assert request.url.params["order"] == "desc"
    assert request.url.params["per_page"] == "10"
    assert request.headers["Accept"] == "application/vnd.github+json"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"
    assert request.headers["User-Agent"] == f"trending-repos-cli/{__version__}"
    assert "Authorization" not in request.headers

    assert repos == [
        Repository(
            full_name="octocat/hello-world",
            description="My first repository on GitHub!",
            stars=2500,
            language="Python",
            url="https://github.com/octocat/hello-world",
            created_at="2026-12-10T08:15:00Z",
        ),
        Repository(
            full_name="octocat/minimal",
            description=None,
            stars=0,
            language=None,
            url="https://github.com/octocat/minimal",
            created_at="2026-12-11T12:00:00Z",
        ),
    ]


@respx.mock
def test_fetch_trending_respects_limit_slice() -> None:
    respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "items": [
                    {
                        "full_name": f"owner/repo-{i}",
                        "description": None,
                        "stargazers_count": 100 - i,
                        "language": "Rust",
                        "html_url": f"https://github.com/owner/repo-{i}",
                        "created_at": "2026-12-10T00:00:00Z",
                    }
                    for i in range(5)
                ]
            },
        )
    )

    repos = fetch_trending(Duration.DAY, limit=2, today=date(2026, 12, 14))
    assert len(repos) == 2
    assert [r.full_name for r in repos] == ["owner/repo-0", "owner/repo-1"]


@respx.mock
def test_fetch_trending_empty_items() -> None:
    respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(200, json={"total_count": 0, "items": []})
    )

    assert fetch_trending(Duration.MONTH, limit=5) == []


@respx.mock
def test_fetch_trending_403_primary_rate_limit() -> None:
    respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(
            403,
            headers={
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": "1700000000",
            },
            json={"message": "API rate limit exceeded"},
        )
    )

    with pytest.raises(RateLimitError) as exc_info:
        fetch_trending()

    assert str(exc_info.value) == "GitHub API rate limit exceeded. Try again after 22:13:20 UTC."
    assert exc_info.value.reset_at == "22:13:20 UTC"


@respx.mock
def test_fetch_trending_403_secondary_rate_limit_message() -> None:
    respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(
            403,
            headers={"X-RateLimit-Remaining": "5"},
            json={"message": "You have exceeded a secondary rate limit."},
        )
    )

    with pytest.raises(RateLimitError) as exc_info:
        fetch_trending()

    assert str(exc_info.value) == "GitHub API rate limit exceeded. Try again later."


@respx.mock
def test_fetch_trending_403_non_rate_limit_raises_api_error() -> None:
    respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(
            403,
            headers={"X-RateLimit-Remaining": "9"},
            json={"message": "Resource not accessible by integration"},
        )
    )

    with pytest.raises(ApiError) as exc_info:
        fetch_trending()

    assert exc_info.value.status_code == 403
    assert str(exc_info.value) == (
        "GitHub API returned status 403: Resource not accessible by integration."
    )


@respx.mock
def test_fetch_trending_429_with_retry_after_seconds() -> None:
    respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(
            429,
            headers={"Retry-After": "60"},
            json={"message": "Too many requests"},
        )
    )

    with pytest.raises(RateLimitError) as exc_info:
        fetch_trending()

    assert re.fullmatch(
        r"GitHub API rate limit exceeded\. Try again after \d{2}:\d{2}:\d{2} UTC\.",
        str(exc_info.value),
    )


@respx.mock
def test_fetch_trending_429_with_http_date_retry_after() -> None:
    respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(
            429,
            headers={"Retry-After": "Mon, 14 Dec 2026 05:30:00 GMT"},
        )
    )

    with pytest.raises(RateLimitError) as exc_info:
        fetch_trending()

    assert str(exc_info.value) == "GitHub API rate limit exceeded. Try again after 05:30:00 UTC."


@respx.mock
@pytest.mark.parametrize(
    ("status_code", "response_kwargs", "expected_message"),
    [
        (
            422,
            {"json": {"message": "Validation Failed"}},
            "GitHub API returned status 422: Validation Failed.",
        ),
        (
            500,
            {"json": {"message": "Internal Server Error"}},
            "GitHub API returned status 500: Internal Server Error.",
        ),
        (
            502,
            {"text": "Bad Gateway upstream"},
            "GitHub API returned status 502: Bad Gateway upstream.",
        ),
        (
            503,
            {},
            "GitHub API returned status 503: Service Unavailable.",
        ),
    ],
)
def test_fetch_trending_http_errors(
    status_code: int,
    response_kwargs: dict[str, object],
    expected_message: str,
) -> None:
    respx.get(GITHUB_SEARCH_URL).mock(return_value=httpx.Response(status_code, **response_kwargs))

    with pytest.raises(ApiError) as exc_info:
        fetch_trending()

    assert exc_info.value.status_code == status_code
    assert str(exc_info.value) == expected_message


@respx.mock
@pytest.mark.parametrize(
    ("exc", "expected_reason"),
    [
        (httpx.ReadTimeout("timed out"), "timed out"),
        (
            httpx.ConnectError("[Errno 11001] getaddrinfo failed"),
            "[Errno 11001] getaddrinfo failed",
        ),
        (httpx.ConnectTimeout(""), "ConnectTimeout"),
    ],
)
def test_fetch_trending_network_errors(exc: httpx.RequestError, expected_reason: str) -> None:
    respx.get(GITHUB_SEARCH_URL).mock(side_effect=exc)

    with pytest.raises(NetworkError) as exc_info:
        fetch_trending()

    assert str(exc_info.value) == f"Network error while contacting GitHub API: {expected_reason}."


@respx.mock
@pytest.mark.parametrize(
    "response_kwargs",
    [
        {"text": "{not valid json"},
        {"json": ["unexpected", "list"]},
        {"json": {"total_count": 1}},
        {"json": {"items": "not-a-list"}},
        {"json": {"items": ["not-a-dict"]}},
        {"json": {"items": [{"full_name": "owner/repo"}]}},
        {
            "json": {
                "items": [
                    {
                        "full_name": "owner/repo",
                        "description": None,
                        "stargazers_count": True,
                        "language": None,
                        "html_url": "https://github.com/owner/repo",
                        "created_at": "2026-12-10T00:00:00Z",
                    }
                ]
            }
        },
    ],
)
def test_fetch_trending_malformed_json_raises_api_error(response_kwargs: dict[str, object]) -> None:
    respx.get(GITHUB_SEARCH_URL).mock(return_value=httpx.Response(200, **response_kwargs))

    with pytest.raises(ApiError) as exc_info:
        fetch_trending()

    assert str(exc_info.value) == "Failed to parse response from GitHub API."


@pytest.mark.parametrize("bad_limit", [0, -1, 101, True])
def test_fetch_trending_rejects_invalid_limit(bad_limit: int) -> None:
    with pytest.raises(ValueError):
        fetch_trending(limit=bad_limit)
