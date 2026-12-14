# GitHub Trending CLI Specification

## Overview

`tr` is a command-line tool that queries the GitHub REST API for trending public repositories and prints them in a readable terminal table or as JSON.

Users specify a time window (`day`, `week`, `month`, or `year`) and a result limit. It does not require GitHub authentication.

## Goals and non-goals

### Goals

- Fetch public repositories created within a user-selected time window, sorted by star count descending.
- Render clear, colorized terminal tables by default via `rich`.
- Support machine-readable JSON output via `--json` for shell pipelines and scripting.
- Handle invalid inputs, network failures, and GitHub API rate limits with clear messages and predictable exit codes.
- Install as a standalone CLI command (`tr`) via `pyproject.toml`.

### Non-goals

- Scraping `github.com/trending` HTML pages.
- Supporting private repositories or OAuth login flows.
- Persisting local caches or historical trend databases.

## CLI interface

```text
tr [OPTIONS]
```

### Options

| Option | Short | Type | Default | Constraints | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `--duration` | `-d` | `enum` | `week` | `day`, `week`, `month`, `year` (case-insensitive) | Time window for repository creation date. |
| `--limit` | `-l` | `int` | `10` | `1 <= limit <= 100` | Maximum number of repositories to display. |
| `--json` | `-j` | `flag` | `false` | Boolean flag | Output raw structured JSON to `stdout` instead of a table. |
| `--version` | `-V` | `flag` | `false` | Eager flag | Print CLI version and exit with code `0`. |
| `--help` | `-h` | `flag` | `false` | Eager flag | Show help text and exit with code `0`. |

### Input validation

- `--duration` values outside `{day, week, month, year}` fail immediately before any network call.
- `--limit` values `< 1` or `> 100` fail immediately because GitHub Search API caps `per_page` at `100`.
- Validation errors write a concise message to `stderr` and exit with code `2`.

## Output formats

### Table mode (default)

Rendered to `stdout` using `rich.table.Table`.

| Column | Source Field | Formatting Rules |
| :--- | :--- | :--- |
| `#` | 1-based index | Right-aligned integer. |
| `Repository` | `full_name` | Bold cyan text (`owner/repo`). |
| `Stars` | `stargazers_count` | Right-aligned, comma-separated (e.g. `12,345`), yellow text. |
| `Language` | `language` | Green text; displays `Unknown` when `null`. |
| `Description` | `description` | Truncated to 80 characters with `...` if longer; displays `No description` when `null` or empty. |

A header above the table shows the active filter, for example:
`Trending GitHub Repositories (Past week, top 10)`

### JSON mode (`--json`)

Writes a UTF-8 JSON array to `stdout` with no ANSI escape codes or status banners. Each item contains:

```json
[
  {
    "rank": 1,
    "full_name": "owner/repo",
    "description": "Short repository summary",
    "stars": 12345,
    "language": "Python",
    "url": "https://github.com/owner/repo",
    "created_at": "2026-12-08T10:00:00Z"
  }
]
```

If `description` or `language` is absent from GitHub, the JSON field is `null`.

### Empty results

When the API returns `0` repositories:

- **Table mode.** Print `No trending repositories found for the selected duration.` to `stdout` and exit `0`.
- **JSON mode.** Print `[]` to `stdout` and exit `0`.

## Error handling and exit codes

All error messages go to `stderr` so `stdout` stays clean for pipes.

| Scenario | Exit Code | User-Facing Message |
| :--- | :--- | :--- |
| Success (including 0 results) | `0` | Normal output |
| Invalid CLI argument | `2` | Typer validation error with allowed values |
| Rate limit exceeded (`403` / `429`) | `1` | `GitHub API rate limit exceeded. Try again after <HH:MM:SS UTC>.` |
| Network or timeout error | `1` | `Network error while contacting GitHub API: <reason>.` |
| Unexpected HTTP error (`4xx` / `5xx`) | `1` | `GitHub API returned status <code>: <message>.` |
| Malformed JSON response | `1` | `Failed to parse response from GitHub API.` |

## Installation and usage

### Prerequisites

- Python `3.11` or newer.

### Installation

Using `uv` (recommended):

```bash
uv tool install .
```

Using `pip` in a local development environment:

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### Usage examples

```bash
# Default: top 10 repositories from the past week
tr

# Top 20 repositories from the past month
tr --duration month --limit 20

# Top 5 repositories from the past day as JSON
tr --duration day --limit 5 --json

# Pipe JSON output into jq
tr -d year -l 10 --json | jq '.[].full_name'
```

## Related documents

- [Architecture specification](./architecture.md)
- [GitHub API integration](./api.md)
