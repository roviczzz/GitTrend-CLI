"""Typer CLI entrypoint for gt."""

from datetime import UTC, datetime
import sys
from typing import Annotated

from rich.console import Console
import typer

from gittrend import __version__
from gittrend.client import fetch_trending
from gittrend.exceptions import GitTrendError
from gittrend.formatter import format_json, render_table
from gittrend.models import Duration

app = typer.Typer(
    add_completion=False,
    context_settings={"help_option_names": ["-h", "--help"]},
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"gt {__version__}")
        raise typer.Exit(code=0)


def _write_utf8_stdout(content: str) -> None:
    encoding = getattr(sys.stdout, "encoding", None)
    if encoding and encoding.lower().replace("_", "-") != "utf-8" and hasattr(sys.stdout, "buffer"):
        sys.stdout.flush()
        sys.stdout.buffer.write(f"{content}\n".encode("utf-8"))
        sys.stdout.buffer.flush()
        return
    typer.echo(content)


@app.command(
    name="gt",
    epilog="Credits: Built by rovic with Python, Typer, Rich, and HTTPX. Powered by the GitHub REST API.",
)
def main(
    duration: Annotated[
        Duration,
        typer.Option(
            "--duration",
            "-d",
            case_sensitive=False,
            help="Time window for repository creation date.",
        ),
    ] = Duration.WEEK,
    limit: Annotated[
        int,
        typer.Option(
            "--limit",
            "-l",
            min=1,
            max=100,
            help="Maximum number of repositories to display.",
        ),
    ] = 10,
    json_output: Annotated[
        bool,
        typer.Option(
            "--json",
            "-j",
            help="Output raw structured JSON to stdout instead of a table.",
        ),
    ] = False,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            callback=_version_callback,
            is_eager=True,
            help="Print CLI version and exit.",
        ),
    ] = False,
) -> None:
    """Query GitHub REST API for trending public repositories."""
    del version
    today = datetime.now(UTC).date()
    try:
        repositories = fetch_trending(duration=duration, limit=limit, today=today)
    except GitTrendError as exc:
        Console(stderr=True).print(
            str(exc),
            style="bold red",
            highlight=False,
            markup=False,
            soft_wrap=True,
        )
        raise typer.Exit(code=1) from exc

    if json_output:
        _write_utf8_stdout(format_json(repositories))
        return

    render_table(repositories, duration=duration, limit=limit, today=today)
