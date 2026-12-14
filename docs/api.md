# GitHub REST API integration

## Endpoint

```http
GET https://api.github.com/search/repositories
```

No authentication header is sent. Only public repositories are queried.

## Request specification

### Query parameters

| Parameter | Value | Description |
| :--- | :--- | :--- |
| `q` | `created:>YYYY-MM-DD` | Filters repositories created strictly after the UTC cutoff date. |
| `sort` | `stars` | Sorts matching repositories by star count. |
| `order` | `desc` | Highest star count first. |
| `per_page` | `<limit>` | Number of results to return (`1` to `100`). |

### Duration to date mapping

Cutoff dates are computed from `datetime.now(datetime.UTC).date()`:

| `--duration` | Offset | Example (if today is `2026-12-14`) | `q` parameter |
| :--- | :--- | :--- | :--- |
| `day` | `-1 day` | `2026-12-13` | `created:>2026-12-13` |
| `week` | `-7 days` | `2026-12-07` | `created:>2026-12-07` |
| `month` | `-30 days` | `2026-11-14` | `created:>2026-11-14` |
| `year` | `-365 days` | `2025-12-14` | `created:>2025-12-14` |

### Headers

```http
Accept: application/vnd.github+json
X-GitHub-Api-Version: 2022-11-28
User-Agent: trending-repos-cli/<version>
```

### Timeouts

- Connect timeout: `5.0` seconds.
- Read timeout: `10.0` seconds.

## Response schema mapping

The GitHub Search API returns a JSON object containing an `items` array. Only the fields below are extracted into the internal `Repository` model:

| GitHub JSON Field | Internal Field | Type | Nullable | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `full_name` | `full_name` | `str` | No | Format `owner/repo`. |
| `description` | `description` | `str \| None` | Yes | May be `null` or empty string. |
| `stargazers_count` | `stars` | `int` | No | Non-negative integer. |
| `language` | `language` | `str \| None` | Yes | Primary language; may be `null`. |
| `html_url` | `url` | `str` | No | Web URL to the repository. |
| `created_at` | `created_at` | `str` | No | ISO-8601 UTC timestamp. |

### Example response snippet

```json
{
  "total_count": 420,
  "incomplete_results": false,
  "items": [
    {
      "full_name": "octocat/hello-world",
      "description": "My first repository on GitHub!",
      "stargazers_count": 2500,
      "language": "Python",
      "html_url": "https://github.com/octocat/hello-world",
      "created_at": "2026-12-10T08:15:00Z"
    }
  ]
}
```

## Rate limits and error handling

Unauthenticated requests to the GitHub Search API are limited to **10 requests per minute** per IP address.

### Status code handling

| HTTP Status | Condition | Domain Exception | Handling |
| :--- | :--- | :--- | :--- |
| `200` | Success | None | Parse `items` array. |
| `403` | `X-RateLimit-Remaining == "0"` or rate-limit message | `RateLimitError` | Read `X-RateLimit-Reset` (Unix epoch) and format reset time in UTC. |
| `429` | Secondary rate limit | `RateLimitError` | Read `Retry-After` or `X-RateLimit-Reset` if present. |
| `422` | Validation failed | `ApiError` | Surface GitHub `message` field. |
| `4xx` / `5xx` | Other HTTP failure | `ApiError` | Surface status code and response `message` if JSON. |
| Timeout / DNS / Connection | `httpx.RequestError` | `NetworkError` | Surface concise network error reason. |

## Related documents

- [Product specification](./spec.md)
- [Architecture specification](./architecture.md)
