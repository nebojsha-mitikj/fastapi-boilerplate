# Transactional PostgreSQL tests

Run the full suite from the repository root on Linux with Bash, OpenSSL,
GNU coreutils, Docker Engine and Docker Compose. GitHub Actions uses the
same suite with coverage enabled on an Ubuntu runner.

```bash
bash scripts/test-postgres.sh -v
```

To measure application statement and branch coverage, run the same
command used in CI:

```bash
bash scripts/test-postgres.sh -v --cov --cov-report=term-missing
```

The report is printed before the disposable test container is removed.
The Docker suite includes PostgreSQL integration tests that quick local
coverage runs skip. No minimum coverage threshold is currently enforced.

Pass pytest arguments to select a test or stop at the first failure.

```bash
bash scripts/test-postgres.sh -x tests/integration/test_transactions.py
```

For a quick run without PostgreSQL, use `uv run pytest -v`. Leave
`RUN_POSTGRES_TESTS` unset. The flag alone cannot enable a database connection.
No development database, `.env` or `.env.testing` is required.

## Isolation

- The launcher uses a unique Compose project, an empty environment file
  and new credentials on each run. It copies only the code, migrations,
  dependency files, Alembic configuration and `.env.example` into the build.
- Checkout, image pulls and dependency installation need network access.
  During testing, both containers run with networking disabled and no
  published ports. The database fixture refuses to connect if any interface
  beyond loopback is present. It uses a private Unix socket for PostgreSQL 18.
- The database lives in memory. Its owner is separate from the restricted
  test role. Pytest receives only the test password and cannot create
  databases or roles. The script removes its own containers on normal exit,
  including after a test failure. It never uses the development volume.
- The migration fixture checks the database, user, server identifier, socket
  transport and role privileges. It passes the verified connection directly
  to Alembic for upgrade and schema checks. A mismatch stops the fixture.
- Keep deployment credentials, AWS roles and access to RDS out of test jobs.
  Standalone online Alembic commands use the application configuration.
  Run those only as separate, deliberate operations on a verified target.

If Docker cannot start or the database fails its health check, fix the
failure and retry. There is no fallback to the application database.

## Writing a test

Use `db_session` for setup and queries, `db_client` for HTTP requests and
`db_app` for test-only routes or dependency overrides. Use the regular
`client` fixture for database-free tests.

```python
import pytest
from httpx2 import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.anyio
async def test_database(db_session: AsyncSession, db_client: AsyncClient) -> None:
    assert await db_session.scalar(text("SELECT 1")) == 1
    assert (await db_client.get("/health")).status_code == 200
```

Finish setup transactions before making requests. Each test gets one outer
transaction. Its sessions and the overridden Dishka session factory use
savepoints on that connection. Teardown rolls back the outer transaction,
including writes committed through those sessions. The normal REQUEST-scoped
provider still creates and closes each HTTP session. For test-only routes on
`db_app`, add `@inject` below the HTTP decorator and use
`FromDishka[AsyncSession]`. For database-free mocks, supply an override
provider to `create_app(settings, providers=(provider,))`.

Keep requests sequential. Separate engines, background workers, other
connections and sequence counters are outside this rollback guarantee.
