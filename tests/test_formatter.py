"""Unit tests for Rich table rendering and JSON formatting."""

from datetime import date
from io import StringIO
import json
import re

from rich.console import Console

from gittrend.formatter import (
    EMPTY_RESULTS_MESSAGE,
    build_table,
    format_description,
    format_json,
    render_table,
)
from gittrend.models import Duration, Repository

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _sample_repos() -> list[Repository]:
    return [
        Repository(
            full_name="octocat/hello-world",
            description="Short repository summary",
            stars=12345,
            language="Python",
            url="https://github.com/octocat/hello-world",
            created_at="2026-12-08T10:00:00Z",
        ),
        Repository(
            full_name="octocat/no-meta",
            description=None,
            stars=42,
            language=None,
            url="https://github.com/octocat/no-meta",
            created_at="2026-12-09T11:30:00Z",
        ),
    ]


def test_format_description_truncation_and_fallbacks() -> None:
    assert format_description(None) == "No description"
    assert format_description("") == "No description"
    assert format_description("   \n\t  ") == "No description"
    assert format_description("Line 1\r\nLine 2") == "Line 1 Line 2"

    exact_80 = "a" * 80
    assert format_description(exact_80) == exact_80

    long_81 = "b" * 81
    truncated = format_description(long_81)
    assert len(truncated) == 80
    assert truncated == ("b" * 77) + "..."


def test_build_table_columns_and_styles() -> None:
    table = build_table(_sample_repos(), Duration.WEEK, 10, today=date(2026, 12, 14))
    assert table.title == (
        "Trending GitHub Repositories (Past week, top 10)\n"
        "2026-12-07 to 2026-12-14 UTC"
    )
    assert [col.header for col in table.columns] == [
        "#",
        "Repository",
        "Stars",
        "Language",
        "Description",
    ]
    assert table.leading == 1
    assert table.columns[0].justify == "right"
    assert table.columns[1].style == "bold cyan"
    assert table.columns[2].justify == "right"
    assert table.columns[2].style == "yellow"
    assert table.columns[3].style == "green"


def test_render_table_formats_rows_fallbacks_and_markup_safely() -> None:
    repos = [
        Repository(
            full_name="owner/bracket-test",
            description="[WIP] Uses [bold]brackets[/bold] and " + ("x" * 70),
            stars=12345,
            language="Go",
            url="https://github.com/owner/bracket-test",
            created_at="2026-12-10T00:00:00Z",
        ),
        Repository(
            full_name="owner/null-fields",
            description="",
            stars=7,
            language=None,
            url="https://github.com/owner/null-fields",
            created_at="2026-12-11T00:00:00Z",
        ),
    ]

    buffer = StringIO()
    console = Console(file=buffer, force_terminal=False, width=160)
    render_table(repos, Duration.MONTH, 20, console=console, today=date(2026, 12, 14))
    output = buffer.getvalue()

    assert "Trending GitHub Repositories (Past month, top 20)" in output
    assert "2026-11-14 to 2026-12-14 UTC" in output
    assert "owner/bracket-test" in output

    tty_buffer = StringIO()
    tty_console = Console(
        file=tty_buffer,
        force_terminal=True,
        legacy_windows=False,
        color_system="truecolor",
        width=160,
    )
    render_table(repos, Duration.MONTH, 20, console=tty_console, today=date(2026, 12, 14))
    tty_output = tty_buffer.getvalue()
    assert "\x1b]8;" in tty_output
    assert "https://github.com/owner/bracket-test" in tty_output
    assert "12,345" in output
    assert "Go" in output
    assert "[WIP] Uses [bold]brackets[/bold]" in output
    assert "..." in output
    assert "owner/null-fields" in output
    assert "Unknown" in output
    assert "No description" in output


def test_render_table_empty_results() -> None:
    buffer = StringIO()
    console = Console(file=buffer, force_terminal=False, width=100)
    render_table([], Duration.WEEK, 10, console=console)

    assert buffer.getvalue().strip() == EMPTY_RESULTS_MESSAGE


def test_format_json_structure_nulls_utf8_and_no_ansi() -> None:
    repos = [
        Repository(
            full_name="octocat/hello-world",
            description="Fast CLI 🚀",
            stars=12345,
            language="Python",
            url="https://github.com/octocat/hello-world",
            created_at="2026-12-08T10:00:00Z",
        ),
        Repository(
            full_name="octocat/minimal",
            description=None,
            stars=99,
            language=None,
            url="https://github.com/octocat/minimal",
            created_at="2026-12-09T10:00:00Z",
        ),
    ]

    raw_json = format_json(repos)
    assert not ANSI_ESCAPE_RE.search(raw_json)
    assert "Fast CLI 🚀" in raw_json

    parsed = json.loads(raw_json)
    assert parsed == [
        {
            "rank": 1,
            "full_name": "octocat/hello-world",
            "description": "Fast CLI 🚀",
            "stars": 12345,
            "language": "Python",
            "url": "https://github.com/octocat/hello-world",
            "created_at": "2026-12-08T10:00:00Z",
        },
        {
            "rank": 2,
            "full_name": "octocat/minimal",
            "description": None,
            "stars": 99,
            "language": None,
            "url": "https://github.com/octocat/minimal",
            "created_at": "2026-12-09T10:00:00Z",
        },
    ]


def test_format_json_empty() -> None:
    assert format_json([]) == "[]"
