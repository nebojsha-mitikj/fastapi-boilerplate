# Developer onboarding

Use this guide after cloning the repository. The [README](../README.md)
is the reference for commands, configuration and the current technology
stack. Run commands from the repository root unless noted otherwise.

## 1. Prepare your environment

The supported baseline for the complete local workflow is Linux with:

- Git and [uv](https://docs.astral.sh/uv/).
- Docker Engine, Docker Compose and BuildKit.
- Bash, OpenSSL and GNU coreutils for the isolated database test launcher.
- A Python-capable editor with EditorConfig support.

Verify the tools are available and the local Docker daemon is running:

```bash
git --version
uv --version
docker --version
docker compose version
docker --context default info
```

The database test launcher intentionally uses the default local Docker
context. Do not point it at a shared or production Docker host.
Use uv to manage Python 3.14 and project dependencies rather than
installing packages globally.

## 2. First-time setup

Follow [Getting started](../README.md#getting-started) to install locked
dependencies, install pre-commit hooks and create your local .env from
.env.example. Set a generated, non-empty local DB_PASSWORD.

Do not overwrite an existing .env. Keep APP_ENV=local and DB_HOST=127.0.0.1
when running the API on the host. Use only local credentials. Check
exported environment variables too, because they can override .env.

Start the local PostgreSQL database and apply migrations:

```bash
docker compose up -d --wait postgres
uv run --locked alembic upgrade head
uv run --locked alembic check
```

Confirm the effective database target is local before every online
migration. Follow [Local PostgreSQL](local-postgres.md) for connection
details and [Database migrations](migrations.md) for schema changes.

Start the API:

```bash
uv run --locked uvicorn app.main:app --reload --no-access-log
```

You should see:

- <http://localhost:8000/health> returning `{"status":"ok"}`.
- <http://localhost:8000/ready> returning `{"status":"ready"}` with PostgreSQL running.
- <http://localhost:8000/docs> showing Swagger UI.
- An X-Request-ID response header when you inspect an HTTP response.

The /health check verifies application liveness; /ready checks database
connectivity. A database outage can make /ready return 503 while /health
still returns 200.
Stop the API with Ctrl+C. Stop PostgreSQL with `docker compose down`
when finished; do not add `-v` unless you deliberately want to delete
the local database volume.

## 3. Learn the application structure

Read the [architecture rules](../.claude/rules/architecture.md) before
implementing a feature, and the [development guidelines](../.claude/CLAUDE.md)
before making changes manually or with AI.

| Location | Responsibility |
| --- | --- |
| app/core/ | Configuration, app factory, database infrastructure and logging |
| app/routers/ | HTTP endpoints and versioned router registration |
| app/schemas/ | API request and response contracts |
| app/services/ | Business logic and transaction ownership |
| app/repositories/ | Database queries when a repository is needed |
| app/models/ | SQLAlchemy models and shared metadata |
| app/exceptions/ | Domain errors and centralized HTTP error handlers |
| tests/ | Unit, feature and isolated PostgreSQL integration tests |

Introduce new layers or dependencies only when there is a concrete
requirement. Keep HTTP details in the API layer, and use the existing
settings, session dependencies, error handling and logging conventions.
Follow the [collection endpoint conventions](api-collections.md) for
pagination, filters and sorting.

## 4. Everyday development

Use uv for dependencies and commit pyproject.toml and uv.lock together
when dependencies change. Keep .env.example synchronized with settings.
If a schema change is needed, create, inspect and test the Alembic
revision alongside the model change.

Run the quick checks before committing:

```bash
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked ty check
RUN_POSTGRES_TESTS=0 uv run --locked --no-env-file pytest -v
uv lock --check
uv audit --locked
```

The quick tests intentionally skip cases that require PostgreSQL. For
database-dependent work, run the full suite:

```bash
bash scripts/test-postgres.sh -v --cov --cov-report=term-missing
```

The full suite uses disposable, network-isolated containers and its own
database credentials. It never needs the development database or
deployment secrets. See [Database tests](database-tests.md) for fixtures
and transactions. Do not change the isolation safeguards to fix a test.

Run the [production container checks](../README.md#production-container)
when changing the Dockerfile, runtime dependencies or startup behavior.

## 5. Git and code review

The boilerplate does not require a particular branching policy. For
shared team development, prefer focused feature branches and pull requests.

- Keep commits small and descriptive.
- Review pre-commit edits before staging and retrying a commit.
- Review generated code and migrations, including AI-generated changes.
- Explain what changed, how it was tested and any configuration or
  migration impact using the [PR template](../.github/pull_request_template.md).
- Check the GitHub Actions run before merging. The quality, postgres and
  image jobs must be green for a change to be considered verified.
- Never commit .env, credentials, tokens, private keys or sensitive test
  fixtures. Never put real deployment credentials into test jobs.

The company repository can define its own review and branch-protection
policy when the team adopts the boilerplate.

## 6. Troubleshooting

| Symptom | What to check |
| --- | --- |
| Settings validation fails | Required fields in .env and exported overrides |
| PostgreSQL is unavailable | Docker daemon, Compose status, local DB host and port |
| Local password fails after an edit | Existing database volumes preserve the original PostgreSQL password |
| Alembic reports a schema mismatch | Local target, registered models, migration head and pending revisions |
| Database tests are skipped | Expected in the quick suite; use the isolated Docker launcher for full tests |
| Container smoke test fails | Build output and container logs; no external database is required |
| Git hook rejects a commit | Review the displayed fixes/errors, stage intended changes and retry |
| CI fails | Open the failed job and expand its failing step |

## Ready to contribute

- [ ] Dependencies installed from the lockfile and Git hooks installed.
- [ ] Local-only settings configured.
- [ ] PostgreSQL and API running; liveness verified.
- [ ] Quick and isolated PostgreSQL test suites pass.
- [ ] Architecture, coding and review conventions understood.
