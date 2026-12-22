# Local PostgreSQL

Run FastAPI on the host and PostgreSQL in Docker. Copy the database
section of `.env.example` into your existing `.env`. On a fresh checkout,
copy the entire example. Generate a value for `DB_PASSWORD` with

```bash
uv run python -c 'import secrets; print(secrets.token_hex(24))'
```

This local account is a database superuser. Changing the password in
`.env` after initialization does not change it in PostgreSQL.

Start the database from the repository root.

```bash
docker compose up -d --wait postgres
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

In psql, run the following query and exit with `\q`.

```sql
SELECT current_database(), current_user, system_identifier
FROM pg_control_system();
```

Run `docker compose up -d --wait --force-recreate postgres`, reconnect,
and repeat the query. The cluster identifier should stay the same.

Stop with `docker compose down`. Adding `-v` deletes the named volume.

## FastAPI sessions

Use `DB_HOST=127.0.0.1` when running the API on the host. Keep the
database name, username, port and initial password used by Compose.

Run the connection test in a separate, disposable PostgreSQL container.
It uses its own credentials and leaves the development database alone.
See [Database tests](database-tests.md) for the full suite.

```bash
bash scripts/test-postgres.sh tests/integration/test_postgres.py -v
```

Dishka supplies one `AsyncSession` per request. Use plain typed
constructor arguments in repositories and services. For direct session
injection (as in readiness), use `FromDishka[AsyncSession]` with
`APIRouter(route_class=DishkaRoute)`. Use `async with session.begin()` around
the full write operation, before its first query. A successful block
commits. An exception rolls it back. Request cleanup closes the session
and discards any uncommitted changes.

Each app container owns at most one engine, created lazily and disposed
on shutdown. The first query opens a connection.
The liveness endpoint and default tests require no running database.
