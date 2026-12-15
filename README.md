# GitTrend (`gt`)

A command-line tool that queries the GitHub REST API for trending public repositories and renders them as a terminal table or JSON. It does not require GitHub authentication.

<img width="1151" height="919" alt="{A208A465-2638-4AE8-BABC-3F7CC59F33C7}" src="https://github.com/user-attachments/assets/54fc8b82-766e-43d8-930b-e27a28f90b13" />


## Prerequisites

- Python `3.11` or newer.

## Installation

### Using `uv` (recommended)

Install as a standalone CLI tool:

```bash
uv tool install .
```

Or set up a local development environment:

```bash
uv sync
```

### Using `pip`

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Usage

```text
gt [OPTIONS]
```

### Options

| Option | Short | Default | Description |
| :--- | :--- | :--- | :--- |
| `--duration` | `-d` | `week` | Time window (`day`, `week`, `month`, `year`, case-insensitive). |
| `--limit` | `-l` | `10` | Maximum number of repositories to display (`1` to `100`). |
| `--json` | `-j` | `false` | Output raw structured UTF-8 JSON to `stdout` instead of a table. |
| `--version` | `-V` | `false` | Print CLI version and exit with code `0`. |
| `--help` | `-h` | `false` | Show help text and exit with code `0`. |

### Examples

```bash
# Default: top 10 repositories from the past week
gt

# Top 20 repositories from the past month
gt --duration month --limit 20

# Top 5 repositories from the past day as JSON
gt --duration day --limit 5 --json

# Pipe JSON output into jq
gt -d year -l 10 --json | jq '.[].full_name'
```

## How it works

1. **CLI validation (`cli.py`).** Typer validates `--duration`, `--limit` (`1` to `100`), and `--json` before any network call. Invalid arguments print an error to `stderr` and exit with code `2`.
2. **GitHub API query (`client.py`).** The client computes a UTC cutoff date (`1`, `7`, `30`, or `365` days ago) and sends an unauthenticated `httpx.get` request to `https://api.github.com/search/repositories` sorted by stars descending. HTTP `403`/`429` rate limits, `4xx`/`5xx` errors, malformed JSON, and network timeouts raise typed domain exceptions that `cli.py` prints to `stderr` with exit code `1`.
3. **Output rendering (`formatter.py`).** Default table mode renders a Rich table with the UTC date range under the title and clickable OSC 8 repository links. `--json` writes a clean UTF-8 JSON array to `stdout` with no ANSI escape codes.

## Development and testing

All tests run offline using `respx` and `typer.testing.CliRunner`:

```bash
pytest
```

## Documentation

- [Product specification](docs/spec.md)
- [Architecture specification](docs/architecture.md)
- [GitHub REST API integration](docs/api.md)

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
