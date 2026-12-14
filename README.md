# Github-Trend-CLI (`tr`)

A command-line tool that queries the GitHub REST API for trending public repositories and renders them as a terminal table or JSON. It does not require GitHub authentication.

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
tr [OPTIONS]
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
tr

# Top 20 repositories from the past month
tr --duration month --limit 20

# Top 5 repositories from the past day as JSON
tr --duration day --limit 5 --json

# Pipe JSON output into jq
tr -d year -l 10 --json | jq '.[].full_name'
```

## Development and testing

All tests run offline using `respx` and `typer.testing.CliRunner`:

```bash
pytest
```

## Documentation

- [Product specification](docs/spec.md)
- [Architecture specification](docs/architecture.md)
- [GitHub REST API integration](docs/api.md)
