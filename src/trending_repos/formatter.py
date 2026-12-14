"""Output formatters for Rich terminal tables and structured JSON."""

from collections.abc import Sequence
from datetime import UTC, date, datetime
import json

from rich.console import Console
from rich.style import Style
from rich.table import Table
from rich.text import Text

from trending_repos.client import compute_cutoff_date
from trending_repos.models import Duration, Repository

MAX_DESCRIPTION_LENGTH = 80
EMPTY_RESULTS_MESSAGE = "No trending repositories found for the selected duration."


def format_description(
    description: str | None,
    max_length: int = MAX_DESCRIPTION_LENGTH,
) -> str:
    """Normalize and truncate a repository description for table display."""
    if not description:
        return "No description"

    cleaned = " ".join(description.splitlines()).strip()
    if not cleaned:
        return "No description"

    if len(cleaned) <= max_length:
        return cleaned

    return f"{cleaned[: max_length - 3]}..."


def build_table(
    repositories: Sequence[Repository],
    duration: Duration,
    limit: int,
    *,
    today: date | None = None,
) -> Table:
    """Build a Rich Table displaying trending repositories."""
    end_date = today if today is not None else datetime.now(UTC).date()
    start_date = compute_cutoff_date(duration, today=end_date)
    title = (
        f"Trending GitHub Repositories (Past {duration.value}, top {limit})\n"
        f"{start_date.isoformat()} to {end_date.isoformat()} UTC"
    )
    table = Table(title=title)
    table.add_column("#", justify="right", no_wrap=True)
    table.add_column("Repository", style="bold cyan", no_wrap=True)
    table.add_column("Stars", justify="right", style="yellow", no_wrap=True)
    table.add_column("Language", style="green", no_wrap=True)
    table.add_column("Description", overflow="fold")

    for rank, repo in enumerate(repositories, start=1):
        language = repo.language if repo.language else "Unknown"
        description = format_description(repo.description)
        table.add_row(
            str(rank),
            Text(repo.full_name, style=Style(link=repo.url)),
            f"{repo.stars:,}",
            Text(language),
            Text(description),
        )

    return table


def render_table(
    repositories: Sequence[Repository],
    duration: Duration,
    limit: int,
    console: Console | None = None,
    *,
    today: date | None = None,
) -> None:
    """Render trending repositories or an empty-state message to a Rich console."""
    target_console = console if console is not None else Console()
    if not repositories:
        target_console.print(
            EMPTY_RESULTS_MESSAGE,
            highlight=False,
            markup=False,
            soft_wrap=True,
        )
        return

    target_console.print(
        build_table(repositories, duration=duration, limit=limit, today=today)
    )


def format_json(repositories: Sequence[Repository]) -> str:
    """Serialize trending repositories into a UTF-8 JSON array string."""
    payload = [
        {
            "rank": rank,
            "full_name": repo.full_name,
            "description": repo.description,
            "stars": repo.stars,
            "language": repo.language,
            "url": repo.url,
            "created_at": repo.created_at,
        }
        for rank, repo in enumerate(repositories, start=1)
    ]
    return json.dumps(payload, indent=2, ensure_ascii=False)
