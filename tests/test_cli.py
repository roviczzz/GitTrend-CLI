"""End-to-end CLI tests using Typer's CliRunner and mocked HTTP responses."""

import json
import re

import httpx
import pytest
import respx
from typer.testing import CliRunner

from trending_repos import __version__
from trending_repos.cli import app
from trending_repos.client import GITHUB_SEARCH_URL

runner = CliRunner()
ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _github_payload(items: list[dict[str, object]]) -> dict[str, object]:
    return {
        "total_count": len(items),
        "incomplete_results": False,
        "items": items,
    }


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_cli_help(flag: str) -> None:
    result = runner.invoke(app, [flag])
    assert result.exit_code == 0
    output = ANSI_ESCAPE_RE.sub("", result.stdout)
    assert "--duration" in output
    assert "--limit" in output
    assert "--json" in output
    assert "Credits: Built by rovic" in output
    assert "--version" in output


@pytest.mark.parametrize("flag", ["--version", "-V"])
def test_cli_version(flag: str) -> None:
    result = runner.invoke(app, [flag])
    assert result.exit_code == 0
    assert result.stdout.strip() == f"tr {__version__}"


@respx.mock
def test_cli_default_table_output() -> None:
    route = respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(
            200,
            json=_github_payload(
                [
                    {
                        "full_name": "octocat/hello-world",
                        "description": "Short summary",
                        "stargazers_count": 12345,
                        "language": "Python",
                        "html_url": "https://github.com/octocat/hello-world",
                        "created_at": "2026-12-08T10:00:00Z",
                    }
                ]
            ),
        )
    )

    result = runner.invoke(app, [], env={"COLUMNS": "140"})

    assert result.exit_code == 0
    assert result.stderr == ""
    assert route.called
    assert route.calls.last.request.url.params["per_page"] == "10"
    assert "Trending GitHub Repositories (Past week, top 10)" in result.stdout
    assert "octocat/hello-world" in result.stdout
    assert "12,345" in result.stdout
    assert "Python" in result.stdout
    assert "Short summary" in result.stdout


@respx.mock
def test_cli_duration_case_insensitive_and_limit_override() -> None:
    route = respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(200, json=_github_payload([]))
    )

    result = runner.invoke(app, ["--duration", "MONTH", "--limit", "25"])

    assert result.exit_code == 0
    assert route.called
    assert route.calls.last.request.url.params["per_page"] == "25"
    assert result.stdout.strip() == "No trending repositories found for the selected duration."


@respx.mock
def test_cli_json_output_clean_stdout() -> None:
    route = respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(
            200,
            json=_github_payload(
                [
                    {
                        "full_name": "astral-sh/uv",
                        "description": "An extremely fast Python package manager.",
                        "stargazers_count": 50000,
                        "language": "Rust",
                        "html_url": "https://github.com/astral-sh/uv",
                        "created_at": "2026-12-13T09:00:00Z",
                    },
                    {
                        "full_name": "owner/no-lang",
                        "description": None,
                        "stargazers_count": 120,
                        "language": None,
                        "html_url": "https://github.com/owner/no-lang",
                        "created_at": "2026-12-13T08:00:00Z",
                    },
                ]
            ),
        )
    )

    result = runner.invoke(app, ["-d", "day", "-l", "5", "-j"])

    assert result.exit_code == 0
    assert result.stderr == ""
    assert route.calls.last.request.url.params["per_page"] == "5"
    assert not ANSI_ESCAPE_RE.search(result.stdout)

    parsed = json.loads(result.stdout)
    assert parsed == [
        {
            "rank": 1,
            "full_name": "astral-sh/uv",
            "description": "An extremely fast Python package manager.",
            "stars": 50000,
            "language": "Rust",
            "url": "https://github.com/astral-sh/uv",
            "created_at": "2026-12-13T09:00:00Z",
        },
        {
            "rank": 2,
            "full_name": "owner/no-lang",
            "description": None,
            "stars": 120,
            "language": None,
            "url": "https://github.com/owner/no-lang",
            "created_at": "2026-12-13T08:00:00Z",
        },
    ]


@respx.mock
def test_cli_json_empty_results() -> None:
    respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(200, json=_github_payload([]))
    )

    result = runner.invoke(app, ["--json"])

    assert result.exit_code == 0
    assert result.stderr == ""
    assert json.loads(result.stdout) == []


@respx.mock
@pytest.mark.parametrize(
    "args",
    [
        ["--duration", "decade"],
        ["-d", "hourly"],
        ["--limit", "0"],
        ["-l", "-5"],
        ["--limit", "101"],
        ["--limit", "abc"],
    ],
)
def test_cli_invalid_arguments_exit_2_without_network(args: list[str]) -> None:
    route = respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(200, json=_github_payload([]))
    )

    result = runner.invoke(app, args)

    assert result.exit_code == 2
    assert result.stdout == ""
    assert result.stderr.strip() != ""
    assert not route.called


@respx.mock
def test_cli_rate_limit_exits_1_with_stderr() -> None:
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

    result = runner.invoke(app, ["--json"])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr.strip() == "GitHub API rate limit exceeded. Try again after 22:13:20 UTC."


@respx.mock
def test_cli_network_error_preserves_brackets_and_exits_1() -> None:
    respx.get(GITHUB_SEARCH_URL).mock(
        side_effect=httpx.ConnectError("[Errno 11001] getaddrinfo failed")
    )

    result = runner.invoke(app, [])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert (
        result.stderr.strip()
        == "Network error while contacting GitHub API: [Errno 11001] getaddrinfo failed."
    )


@respx.mock
def test_cli_unexpected_http_error_exits_1() -> None:
    respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(500, json={"message": "Internal Server Error"})
    )

    result = runner.invoke(app, [])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr.strip() == "GitHub API returned status 500: Internal Server Error."


@respx.mock
def test_cli_malformed_json_exits_1() -> None:
    respx.get(GITHUB_SEARCH_URL).mock(
        return_value=httpx.Response(200, text="<html>not json</html>")
    )

    result = runner.invoke(app, ["--json"])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr.strip() == "Failed to parse response from GitHub API."
