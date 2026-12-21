# Database migrations

Run Alembic from the project root. Online commands use the same settings as
FastAPI. Confirm the target database before applying a migration. Run migrations
once per deployment, independently of API startup.

## Local setup

Follow [Local PostgreSQL](local-postgres.md) to configure `.env`, then run

```bash
docker compose up -d --wait postgres
uv run alembic upgrade head
uv run alembic current
uv run alembic check
```

Until the first model is added, there is no revision ID to display. Alembic
may create its own `alembic_version` table.

## Change the schema

1. Start from a local database at the current migration head.
2. Define the model using `Base` from `app.models.base`. Import the model in
   `app/models/__init__.py` and add it to `__all__` so Alembic loads it.
3. Give each check constraint a short name, such as `positive_quantity`.
   The shared naming convention adds the prefix and table name.
4. Run `uv run alembic revision --autogenerate -m "create users"` with a
   message describing the change. Ruff checks and formats the new file.
5. Review both functions in the generated revision. Verify renames carefully
   because a drop and an add can destroy data.
6. Run `uv run alembic upgrade head` and `uv run alembic check`. Commit the
   model and revision together.

Use `uv run alembic upgrade head --sql` to print SQL from an empty database
to head without connecting. Test `uv run alembic downgrade -1` only on a
disposable database, then upgrade again.
