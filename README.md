# FastAPI Boilerplate

A reusable FastAPI starting point for production REST APIs: layered
architecture, typed settings, structured JSON logging, a consistent error
envelope, async SQLAlchemy with PostgreSQL, Alembic migrations and an
isolated, containerized test suite and a production Docker image.

Python 3.14 · FastAPI · Dishka · Pydantic · SQLAlchemy · Alembic · Loguru · uv

## Requirements

- [uv](https://docs.astral.sh/uv/) (installs Python 3.14 when needed)
- Docker Engine with Docker Compose and BuildKit, for PostgreSQL, tests
  and production image builds
- Bash, OpenSSL and GNU coreutils (Linux), for the test launcher

## Getting started

New contributors: follow the [developer onboarding guide](docs/onboarding.md).

```bash
uv sync --locked
uv run --locked pre-commit install
cp -n .env.example .env
uv run python -c 'import secrets; print(secrets.token_hex(24))'
```

Paste the generated value into `DB_PASSWORD` in `.env`. The setting is
required even before the API uses the database.

Start the API:

```bash
uv run uvicorn app.main:app --reload --no-access-log
```

- Liveness: <http://localhost:8000/health>
- Database readiness: <http://localhost:8000/ready> (requires PostgreSQL)
- API docs: <http://localhost:8000/docs> (disabled in production)
- Versioned endpoints live under `/api/v1`.

The API connects to PostgreSQL on its first query, so it starts without a
running database.

## Local PostgreSQL and migrations

> **Warning**
> Online Alembic commands use the application's database
> configuration. Verify the target database before running
> migrations, especially when using staging or production
> credentials.

```bash
docker compose up -d --wait postgres
uv run alembic upgrade head
uv run alembic check
```

Stop with `docker compose down`. Adding `-v` deletes the database volume.
See [Local PostgreSQL](docs/local-postgres.md) and
[Database migrations](docs/migrations.md).

## Production container

Build the release image from the repository root:

```bash
docker build --pull --tag fastapi-boilerplate:local .
bash scripts/test-image.sh fastapi-boilerplate:local
```

The multi-stage Dockerfile installs only locked runtime dependencies
with uv, then copies the virtual environment, application and Alembic
files into a slim Python 3.14 runtime. The final image has no uv,
development dependencies or tests. The application runs as UID/GID
10001 and serves HTTP on port 8000 using one Uvicorn process, without
reload or duplicate Uvicorn access logs.

The build context excludes local environment files, Git metadata,
tests and local virtual environments. Keep credentials out of source
code; inject deployment-specific settings at runtime. Do not pass
secrets as build arguments or copy them into the image.

The smoke test uses disposable credentials, disabled networking and
a read-only root filesystem. It checks liveness, request IDs, disabled
production documentation, the non-root runtime, the absence of
development tooling and the offline migration command. It does not
connect to PostgreSQL or require a local .env, and removes its container
after the run.

To run the image with a real database, provide the required settings
from a separate deployment environment file or your deployment platform:

```bash
docker run --rm -p 127.0.0.1:8000:8000 \
  --env-file /secure/path/to/deployment.env \
  fastapi-boilerplate:local
```

The file is external to this repository and image. Use Docker's
unquoted `KEY=value` syntax and set `APP_ENV`, `APP_URL`, `DB_HOST`,
`DB_DATABASE`, `DB_USERNAME` and `DB_PASSWORD` for the intended
environment. Set `DB_PORT` if needed. The database host must be reachable
from the container; its loopback address is not the host machine.
Application logs go to stdout in staging and production.

The image contains Alembic so deployment can run migrations separately
from starting the API. Confirm the target and network configuration
before running an online migration:

```bash
docker run --rm --env-file /secure/path/to/deployment.env \
  fastapi-boilerplate:local alembic upgrade head
```

The API does not automatically run migrations at startup. The Docker
health check uses `/health` and verifies liveness, not database readiness.
Use /ready for database connectivity checks. Image publishing and
deployment are separate work.
The Python base image tag tracks patch updates; rebuild periodically.
The dependency audit does not scan the base image's OS packages.

## Tests and code quality

### Full suite in Docker

```bash
bash scripts/test-postgres.sh -v
```

CI runs the same suite with coverage enabled. Each run:

1. Builds a test image from `uv.lock` (`uv sync --locked` fails if the lock
   file is out of date).
2. Starts a disposable, network-isolated PostgreSQL 18 database in memory
   with new credentials.
3. Runs pytest in the test container. The transactional database
   fixtures apply migrations to head and run Alembic's schema
   consistency check.
4. Removes its containers, image and temporary files, also after failures
   or interruption.

The separate CI quality job runs linting, formatting, type checking,
quick tests and dependency auditing.

The test launcher never reads `.env` or touches the development database.
Extra arguments go to pytest:

```bash
bash scripts/test-postgres.sh -x                       # stop at the first failure
bash scripts/test-postgres.sh tests/integration -v     # one directory
bash scripts/test-postgres.sh -k transactions -v       # filter by name
```

See [Database tests](docs/database-tests.md) for fixtures and isolation
details.

### Editor and Git hooks

Enable EditorConfig support in your editor. Install the Git hook once per
clone using the getting-started command above. Keep `uv` on the PATH used
by Git, including when committing through your IDE.

Before a commit, pre-commit checks staged files for conflict markers,
invalid YAML and TOML, and new files over 1 MiB. It fixes whitespace,
final newlines and Python formatting, and applies safe Ruff fixes.
Markdown hard breaks are preserved. If a hook changes a file, review
`git diff`, stage the intended changes and retry the commit.

Run the hooks across the repository manually with
`uv run --locked pre-commit run --all-files`. This may edit files.
Tests run separately.

### Static type checking

Run `uv run --locked ty check` to check `app/`, `tests/` and `alembic/`.
The pre-commit hook checks all three directories when you stage Python
files, type stubs, `pyproject.toml` or `uv.lock`. This catches callers
affected by a signature change, even when their files are unchanged.
An unawaited coroutine fails the check. Run pytest separately to check
runtime behavior.

### Test coverage

Measure application statement and branch coverage with pytest-cov.
Tests and Alembic migration scripts are outside the application coverage
scope. Coverage is opt-in and leaves ordinary pytest commands unchanged.

```bash
# Quick run, without PostgreSQL
uv run --locked pytest --cov --cov-report=term-missing

# Quick run with a browsable report at htmlcov/index.html
uv run --locked pytest --cov --cov-report=term-missing --cov-report=html

# Full run, including PostgreSQL integration tests
bash scripts/test-postgres.sh -v --cov --cov-report=term-missing
```

The report shows missing lines, partially covered branches and a total
percentage. Use the full suite for the most representative baseline.
There is no minimum coverage threshold yet. Add meaningful tests for
uncovered behavior instead of optimizing for the percentage alone.

Local HTML and coverage data are ignored by Git. The isolated test
container is disposable, so its coverage output is reported in the
terminal and CI logs. Reports written inside that container are removed
with it.

### Quick local checks

```bash
uv run pytest -v               # PostgreSQL tests are skipped
uv run ty check
uv run ruff check .
uv run ruff format --check .
uv run ruff format .           # apply formatting
uv lock --check
```

## Continuous integration

`.github/workflows/tests.yml` runs three independent jobs on pull requests
and pushes to `main`:

- `quality`: locked dependency installation, Ruff linting and formatting,
  ty, database-free tests and a dependency vulnerability audit.
- `postgres`: the full network-isolated PostgreSQL suite, migration
  checks and application branch coverage.
- `image`: build the production image and smoke-test it without a
  database. See Production container above.

Reproduce the quality checks locally without modifying files:

```bash
uv sync --locked
uv run --locked --no-env-file ruff check .
uv run --locked --no-env-file ruff format --check .
uv run --locked --no-env-file ty check
RUN_POSTGRES_TESTS=0 uv run --locked --no-env-file pytest -v
uv audit --locked
```

The audit uses uv's built-in scanner and requires internet access.
It includes development and runtime dependencies. Findings or audit
errors fail the job; investigate them rather than bypassing the check.
CI uses uv 0.14.0, matching the isolated test image.

Reproduce the PostgreSQL job locally:

```bash
bash scripts/test-postgres.sh -v --cov --cov-report=term-missing
```

No staging or production database credentials are needed by any job.
CI does not publish images or deploy the application.

## Project layout

```
app/
  core/          settings, app factory, database, logging
  routers/       health check and versioned API routers (v1/)
  middleware/    request IDs and request logging
  exceptions/    domain errors and the global error handlers
  schemas/       request, response and error schemas
  models/        SQLAlchemy models (Base with naming convention)
  dependencies/  Dishka container and dependency providers
  enums/         shared enums (Environment, LogLevel)
alembic/         migration environment and versions
docker/          PostgreSQL test database init SQL
tests/           unit/, integration/, feature/ and PostgreSQL fixtures
scripts/         isolated database tests and production image smoke test
docs/            operational guides
```

Architectural conventions are in
[.claude/rules/architecture.md](.claude/rules/architecture.md).

## Reference implementation

The [`example/crud`](https://github.com/nebojsha-mitikj/fastapi-boilerplate/tree/example/crud)
branch builds a small Project and Task API on this boilerplate. Start with its
`docs/task-management.md`, which follows a request through every layer. It shows:

- Models, `string_enum` columns and an Alembic migration
- Create, update (PUT) and response schemas with validation
- Class-based repositories and services wired with Dishka
- Transactions, row locking and domain exceptions
- Pagination, filtering and sorting
- A seed command using a Dishka request scope, factories, and unit,
  integration and feature tests

Use it as a reference when implementing new functionality. It is rebased onto
`main` when conventions change, and CI runs on it. Its endpoints have no
authentication, so never merge it into `main` or deploy it.

## Further reading

- [Collection endpoints and readiness](docs/api-collections.md)
- [Local PostgreSQL](docs/local-postgres.md)
- [Database migrations](docs/migrations.md)
- [Database tests](docs/database-tests.md)
- [Request IDs](docs/request-ids.md)
- [HTTP request logging](docs/request-logging.md)
