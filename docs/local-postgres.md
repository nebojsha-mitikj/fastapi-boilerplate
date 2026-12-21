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
