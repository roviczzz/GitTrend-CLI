# Architecture specification

## Tech stack

| Layer | Choice | Rationale |
| :--- | :--- | :--- |
| Language | Python `>=3.11` | Built-in `datetime.UTC`, modern type hints (`X \| Y`), fast iteration. |
| CLI Framework | `typer` | Type-hint driven argument parsing, automatic `--help`, built on Click. |
| Terminal UI | `rich` | Clean tables, color styling, automatic width wrapping, and stderr console support. |
| HTTP Client | `httpx` | Synchronous API with explicit timeouts, clean exception hierarchy, easy mocking. |
| Packaging | `pyproject.toml` (`hatchling`) | Standard PEP 621 metadata and console script entry point (`tr`). |
| Testing | `pytest` + `respx` | Deterministic HTTP mocking for `httpx` and `typer.testing.CliRunner` for CLI tests. |

## Project layout

```text
Github-Trend-CLI/
├── docs/
│   ├── spec.md
│   ├── architecture.md
│   └── api.md
├── src/
│   └── trending_repos/
│       ├── __init__.py       # Package version (__version__)
│       ├── cli.py            # Typer entrypoint, argument parsing, exit code mapping
│       ├── models.py         # Duration enum and immutable Repository dataclass
│       ├── client.py         # GitHub REST API client and date-window calculation
│       ├── formatter.py      # Rich table renderer and JSON serializer
│       └── exceptions.py     # Domain exceptions (RateLimitError, NetworkError, ApiError)
├── tests/
│   ├── test_client.py        # Query construction, date math, HTTP error mapping
│   ├── test_formatter.py     # Table rendering and JSON serialization
│   └── test_cli.py           # End-to-end CLI runner tests with mocked HTTP
├── pyproject.toml
└── README.md
```

## Module responsibilities

- **`models.py`.** Defines `Duration(StrEnum)` (`day`, `week`, `month`, `year`) and a frozen `Repository` dataclass. Keeps external JSON shapes out of the rest of the codebase.
- **`exceptions.py`.** Defines typed domain errors (`TrendingReposError`, `RateLimitError`, `NetworkError`, `ApiError`) so `cli.py` maps them to `stderr` messages and exit code `1`.
- **`client.py`.** Computes the UTC cutoff date for a `Duration`, sends the `httpx.get` request with timeouts and GitHub headers, validates status codes, and parses items into `list[Repository]`.
- **`formatter.py`.** Converts `list[Repository]` into either a `rich.table.Table` or a JSON string. Contains no network or CLI exit logic.
- **`cli.py`.** Thin boundary layer. Parses CLI options via Typer, calls `client.fetch_trending()`, passes results to `formatter`, and handles exceptions.

## Data flow

```mermaid
flowchart LR
    A["CLI Args (--duration, --limit, --json)"] --> B["cli.py (Typer Validation)"]
    B --> C["client.py (Compute UTC Cutoff Date)"]
    C --> D["GitHub Search API (httpx)"]
    D -->|200 OK| E["models.py (Parse Repository List)"]
    D -->|Error / Timeout| F["exceptions.py -> stderr + Exit 1"]
    E -->|--json false| G["formatter.py (Rich Table -> stdout)"]
    E -->|--json true| H["formatter.py (JSON Array -> stdout)"]
```

## Packaging entry point

`pyproject.toml` exposes the CLI binary:

```toml
[project.scripts]
tr = "trending_repos.cli:app"
```

## Testing strategy

All automated tests run offline without hitting `api.github.com`.

1. **Client unit tests (`tests/test_client.py`)**:
   - Verify UTC date calculation for `day` (1d), `week` (7d), `month` (30d), and `year` (365d).
   - Mock `GET https://api.github.com/search/repositories` with `respx` for `200`, `403` (rate limit), `429`, `500`, timeout, and malformed JSON.
   - Verify `null` `description` and `language` fields parse without error.
2. **Formatter unit tests (`tests/test_formatter.py`)**:
   - Verify description truncation at 80 characters and fallback text for `null` fields.
   - Verify `--json` output parses cleanly with `json.loads()` and contains no ANSI escape sequences.
3. **CLI integration tests (`tests/test_cli.py`)**:
   - Invoke `app` via `typer.testing.CliRunner`.
   - Verify default flags, valid overrides, invalid `--duration` / `--limit` (exit code `2`), empty results (exit code `0`), and API failure handling (exit code `1`).

## Related documents

- [Product specification](./spec.md)
- [GitHub API integration](./api.md)
