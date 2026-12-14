"""Domain models for trending GitHub repositories."""

from dataclasses import dataclass
from enum import StrEnum


class Duration(StrEnum):
    """Supported time windows for trending repository queries."""

    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    YEAR = "year"


@dataclass(frozen=True, slots=True)
class Repository:
    """Normalized trending repository metadata returned by the GitHub Search API."""

    full_name: str
    description: str | None
    stars: int
    language: str | None
    url: str
    created_at: str
