# HTTP request logging

Request logging defaults to enabled outside testing. Explicit settings
override defaults. Set `LOG_REQUESTS_ENABLED=false` to disable summaries.
Request IDs and exception logging remain active.

`LOG_REQUESTS_EXCLUDE_PATHS` is a JSON array of exact paths. It defaults
to `["/health"]`. Use `[]` to include health checks.

Successful responses and redirects log at INFO. Responses taking at least
`LOG_REQUESTS_SLOW_MS` (default 1000) and 4xx responses log at WARNING.
5xx responses log at ERROR. The global `LOG_LEVEL` still applies.

Duration ends when the final response body is sent. Interrupted responses
are marked incomplete. Logs use route templates, `<no-template>` for endpoints
without a template, or `<unmatched>` for unknown URLs. They omit
query strings, headers and bodies.

Run `uv run uvicorn app.main:app --reload --no-access-log` to avoid
duplicate Uvicorn access logs.
