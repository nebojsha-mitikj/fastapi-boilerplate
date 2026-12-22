# Application Architecture

## Overview

The application follows a layered architecture organized
by technical responsibility.

Each layer should have a clear purpose and remain independently
maintainable and testable.

The application should remain a modular monolith unless requirements
justify a different architecture.

## Directory Responsibilities

### app/main.py

The application entry point connects configuration to the factory.

- Import `get_settings` from `app.core.config`.
- Import `configure_logging` from `app.core.logging`.
- Import `create_app` from `app.core.factory`.
- Resolve settings, configure logging, then expose the ASGI application:

      settings = get_settings()
      configure_logging(settings)
      app = create_app(settings)

Importing this module loads and validates the runtime settings.
Keep router registration, business logic and database queries out of
this module.

### app/core/

Shared application configuration and infrastructure.

Examples:

- Application settings.
- Database engine and session factory.
- Logging configuration.
- Security utilities.
- Infrastructure initialization.

Keep shared infrastructure independent of HTTP request handling
where practical.

#### app/core/config.py

Define typed application settings using Pydantic Settings.
Use `get_settings()` to cache the runtime configuration.

- Keep `APP_ENV`, `APP_URL`, `DB_DATABASE`, `DB_USERNAME` and
  `DB_PASSWORD` required.
- Keep defaults and supported values consistent with `.env.example`.
- Document local overrides when they differ from code defaults.
- Keep settings immutable. Create a new instance for a different configuration.

#### app/core/database.py

`database_session_factory(settings)` creates the async engine, yields an
`async_sessionmaker` (`expire_on_commit=False`) and disposes the engine
on exit.

- Enter it from the APP-scoped Dishka database provider or an explicit
  CLI/job resource scope. Each app container owns at most one engine,
  created lazily on first resolution. Do not create engines at module scope.
- Do not connect at startup. The first query opens a connection, so
  `/health` and database-free tests run without PostgreSQL.
- Keep `hide_parameters=True`, so SQL parameters stay out of logs
  and errors.

#### app/core/factory.py

Define `create_app(settings: Settings, *, providers=()) -> FastAPI`.
Each call builds a fresh `Application`, a `FastAPI` subclass that keeps the supplied
settings on `self.settings`.

- Configure the application title and debug flag.
- Enable debug mode only when `APP_DEBUG` is true and the
  environment is local or testing.
- Always disable debug mode in staging and production.
- Disable Swagger UI, ReDoc and the OpenAPI endpoint in production.
- Register the health router at the root and the v1 router under
  `settings.api_v1_prefix`.
- Register exception handlers and routers in `create_app`.
- Build a fresh Dishka async container for each application, using
  `create_container(settings, *providers)`. Install the official FastAPI
  integration with `setup_dishka`. Close the container in
  `Application._lifespan` using a finally block. Optional additional
  providers allow explicit test overrides. Never share a container
  across separate applications.
- Install our request ID and logging wrappers in
  `Application.build_middleware_stack()`, not with `add_middleware()`.
  That keeps them outside the server error handler, so
  unhandled 500 responses still get a request ID and a request log.
  Keep `RequestIdMiddleware` outermost. Dishka installs its own scope
  middleware via `setup_dishka` inside these wrappers.

Keep the factory independent of `app.main`. Do not call
`get_settings()` inside the factory or create an application at
module scope in this file.

#### app/core/logging.py

Centralize application logging configuration using Loguru.

- Configure logging once during application initialization.
- Emit structured JSON logs to stdout in all environments.
- Support optional local file logging with rotation and retention.
- Use UTC timestamps.
- Use `logger.bind()` for structured contextual information.
- Avoid configuring logging inside individual application modules.
- Never log credentials, authentication tokens or sensitive data.

Application modules should import the shared logger directly
from Loguru.

Keep logging configuration independent of the application factory.

### app/routers/

HTTP endpoints and request handling.

Routers serve as application controllers.

Responsibilities:

- Define HTTP methods and endpoint paths.
- Accept and validate incoming requests.
- Resolve dependencies.
- Handle HTTP-specific concerns.
- Delegate business operations to services.
- Define response schemas and HTTP status codes.

Keep routers thin.

Avoid complex business logic, external API calls and complex
database queries directly inside routers.

Simple CRUD operations may access the database directly when
additional layers provide no meaningful benefit.

#### app/routers/responses.py

Use the typed OpenAPI response definitions on routes where they apply.
For example, a DELETE with an integer path parameter that can fail with a
missing resource or a conflict can declare
`responses=VALIDATION_RESPONSE | NOT_FOUND_RESPONSE | CONFLICT_RESPONSE`.
Include `VALIDATION_RESPONSE` on routes with validated inputs so OpenAPI
describes our own 422 envelope. Group common errors at router level only
when every endpoint can return them. `AUTH_RESPONSES` groups 401 and 403.
These declarations document behavior. The exception handlers produce the
actual responses. Treat the shared dictionaries as constants.

The quick suite checks every documented 422 in the application OpenAPI schema.
If a test reports a method and path, include VALIDATION_RESPONSE in that
operation's responses. FastAPI otherwise generates its own validation schema
for typical routes with path, query or body inputs. Routes with no 422 stay
unchanged. See tests/feature/test_openapi_contract.py.

#### app/routers/health.py

Expose `GET /health` as an unversioned liveness check. Return HTTP 200
with `{"status": "ok"}` when the application can respond. Keep this
endpoint independent of databases and external services.

Expose `GET /ready` separately as a database readiness check. Use
`FromDishka[AsyncSession]` to execute SELECT 1 within a two-second query timeout.
Return HTTP 200 with {"status": "ready"} on success, or the standard
HTTP 503 error envelope on database failure or timeout. Do not expose
connection details. Keep Docker liveness independent of readiness.

### app/routers/v1/

Version 1 of the public API.

Organize routers by domain or resource.

Examples:

- users.py
- surveys.py
- payouts.py

Use `APIRouter(route_class=DishkaRoute)` to group related endpoints
that use Dishka. Each resource module owns its resource prefix, tags
and endpoint paths. Annotate injected application dependencies as
`FromDishka[UserService]`. Do not combine implicit route injection
with an explicit `@inject` on the same endpoint. The quick suite inspects
registered HTTP endpoint annotations (including nested routers) and fails
if an unresolved FromDishka parameter remains. See
tests/feature/test_dishka_contract.py.

#### app/routers/v1/router.py

Collect v1 resource routers using `router.include_router(...)`.
Apply the API version prefix once in `app/core/factory.py`.

For example, to expose `GET /api/v1/users` with the default prefix,
define a router with `prefix="/users"` and `@router.get("")` in
`users.py`, then register `users.router` in this module.
Adding a v1 resource requires no changes to the factory or entry point.

### app/models/

SQLAlchemy ORM models.

Responsibilities:

- Database table definitions.
- Columns and data types.
- Primary and foreign keys.
- Relationships.
- Indexes and constraints.
- Database-related entity behavior.

Use modern SQLAlchemy typed mappings.

Define models on `Base` from `app.models.base`. Its naming convention
names keys, indexes and constraints, so give check constraints only a
short name such as `positive_quantity`.

- Import each model in `app/models/__init__.py` so SQLAlchemy
  registers it with `Base.metadata` and Alembic detects it.
- Include each imported model in `__all__`.

See docs/migrations.md.

Avoid HTTP-specific logic, external API communication and
application workflow orchestration.

#### app/models/mixins.py

Import `TimestampMixin` from `app.models.mixins` and opt in with
`class Project(TimestampMixin, Base):`. Generate and review the migration
when adding these columns to a model. PostgreSQL supplies both timestamps
on insert. SQLAlchemy sets updated_at on updates that omit that column.
Raw SQL writers must set it themselves. PostgreSQL now() uses transaction
start time, so multiple writes in one transaction can share a timestamp.
For ordinary ORM writes, await session.flush() before serializing the model.
The mixin enables eager_defaults and marks updated_at with FetchedValue so
PostgreSQL RETURNING supplies the value without a manual refresh. A model
overriding __mapper_args__ must preserve eager_defaults=True. FetchedValue
does not install a database trigger. See tests/integration/test_timestamp_mixin.py.

#### app/models/types.py

Map every enum column with `string_enum(EnumClass, name="<column>")`, e.g.
`status: Mapped[OrderStatus] = mapped_column(string_enum(OrderStatus, name="status"))`.
Define the enum as a `StrEnum` in `app/enums/`. The helper stores enum
values, not member names, so the database matches the API. It uses VARCHAR
sized to the longest value with a CHECK constraint named
`ck_<table>_<column>` through the naming convention, and rejects strings
outside the enum before they reach the database. Do not use native
PostgreSQL enum types. Adding, renaming or removing a value changes the
CHECK constraint and needs a migration; renaming a stored value also needs
a data update. See tests/unit/test_model_types.py.

### app/schemas/

Pydantic request and response schemas.

Responsibilities:

- Request validation.
- Response serialization.
- API data contracts.
- Field constraints.
- Input normalization.

Use descriptive names such as:

- UserCreate
- UserUpdate
- UserResponse
- UserListResponse

Keep database models separate from public API schemas.

Only expose fields explicitly intended for API consumers.

Write schemas follow the HTTP method:

- `UserCreate` backs POST. Optional fields may have defaults.
- `UserUpdate` backs PUT, which replaces every writable field. Declare all
  of them without defaults. Declare nullable fields as `str | None` with no
  default: omitting one returns 422, and sending `null` clears it. Never
  derive an update schema from its create schema, because inherited
  defaults would silently reset omitted fields.
- Share field constraints between them through `Annotated` aliases in the
  schema module, e.g. `UserName = Annotated[str, Field(min_length=1, max_length=100)]`.
- Forbid unknown fields with `ConfigDict(extra="forbid")` on write schemas.

#### app/schemas/pagination.py

Use PaginationParams for page and per_page (1-based pages, default
20 items, maximum 100). Define resource-specific filters and sort
fields in one typed query model; reject unknown parameters and use
explicit SQLAlchemy expressions for allowed sort fields. Return
Page[ResourceResponse] with data and meta for paginated collections.

Use app/core/pagination.py for ordered, unpaginated SQLAlchemy selects
with one row per item. Apply authorization and filters before counting
and paginating; include a unique tie-breaker in the ordering.
See docs/api-collections.md.

#### app/schemas/error.py

`ErrorResponse` is the single API error contract returned by all
exception handlers.

- `code`: stable, machine-readable identifier.
- `message`: human-readable summary safe for clients.
- `errors`: optional field-to-messages map for validation failures.

### app/dtos/

Internal Data Transfer Objects.

Use DTOs when an operation requires a dedicated internal
representation of data.

Examples:

- Combining validated request data with authenticated user data.
- Passing structured data between services.
- Representing internal business operations.
- Defining background job payloads.

DTOs are optional.

Reuse existing schemas when they already represent the required
data and doing so preserves appropriate architectural boundaries.

Avoid creating duplicate DTOs and schemas with identical purposes.

### app/services/

Application business logic and use cases.

Responsibilities:

- Implement business rules.
- Coordinate application workflows.
- Enforce business invariants.
- Manage transaction boundaries.
- Coordinate repositories and integrations.
- Perform business-level authorization checks.

Services should be reusable across HTTP endpoints, background
jobs and CLI commands.

Avoid dependencies on HTTP requests, HTTP responses and
framework-specific dependency injection.

Prefer constructor injection with plain typed dependencies, e.g.
`__init__(self, session: AsyncSession, user_repository: UserRepository)`.
Use descriptive route parameters such as `user_service` and
`user_create_data`; avoid generic `service` and `data`. The layer
that owns a write, normally the service, wraps the whole operation in
`async with session.begin()` before its first query. The block commits
on success and rolls back on any exception, including `DomainError`.
Nothing commits at request end. See docs/local-postgres.md.

Raise application-specific exceptions where appropriate.

Avoid creating services that only forward calls without
providing meaningful behavior.

### app/repositories/

Database access and reusable query logic.

Responsibilities:

- Complex database queries.
- Reusable filtering and retrieval operations.
- Persistence operations.
- Database-specific optimizations.

Repositories are optional for straightforward database operations.

Repositories should generally:

- Receive database sessions through their constructors or arguments.
- Participate in transactions managed by their callers.
- Avoid committing transactions independently.
- Use flush when database-generated values are required.

Avoid generic base repositories and unnecessary wrappers around
SQLAlchemy functionality.

### app/enums/

Reusable enumerated values.

Examples:

- Environment
- LogLevel
- UserStatus
- TransactionType
- PayoutStatus
- FileType

Use enums for fixed sets of meaningful values shared across
application layers.

Prefer StrEnum for string-based enumerations where appropriate.

Avoid scattering magic strings throughout the application.

### app/dependencies/

Dishka dependency composition and HTTP-bound dependencies.

- `container.py` exposes `create_container(settings, *providers)`. Its
  SettingsProvider supplies the exact immutable Settings at Scope.APP,
  independently of database infrastructure. Register application
  providers here as functionality is added.
- `database.py` supplies the database session factory at Scope.APP and
  AsyncSession at Scope.REQUEST.
- Use Scope.REQUEST for repositories and services that depend on a
  session. The container caches one instance of each dependency per
  request. All such repositories and services share the same session.
- Use Scope.APP for shared infrastructure only when safe across requests.
  Never inject a request-scoped dependency into an APP-scoped object.
- The session provider closes the session when the request scope exits.
  It never commits. Services own transaction boundaries.
- Use FastAPI Depends for HTTP-specific concerns where appropriate,
  not to manually construct services, repositories or database sessions.
  A standalone dependency or direct app route that consumes FromDishka
  needs the explicit @inject decorator.
- Keep services and repositories independent of Dishka and FastAPI.
  Do not inject the container or resolve dependencies inside them.

Register new constructors in a focused provider under app/dependencies/
using provide or provide_all. For example, when a real user domain exists:

    class UserProvider(Provider):
        scope = Scope.REQUEST
        repositories = provide_all(UserRepository)
        services = provide_all(UserService)

Pass UserProvider() to make_async_container in container.py. The
container resolves typed constructor arguments automatically. Do not
create speculative providers, generic repositories or a parallel DI layer.

For test substitutions, create a Provider with an explicit override
(provide(..., override=True)) and pass it to create_app via providers.
Do not override Dishka dependencies with FastAPI dependency_overrides.
Direct service unit tests can construct the service with fake dependencies
without starting a container. The production container validates the
registered dependency graph when it is created.

### app/exceptions/

Application-specific exceptions and exception handlers.

Responsibilities:

- Define meaningful application exceptions.
- Centralize exception-to-HTTP-response mapping.
- Maintain consistent API error responses.
- Handle application-level failures.

Keep business exceptions independent of HTTP status codes
where practical.

Avoid exposing sensitive implementation details to clients.

#### app/exceptions/base.py

Define application exceptions as subclasses of `DomainError`.

- Give each exception a stable `code` and a client-safe `public_message`.
- Keep exceptions independent of HTTP status codes.
- Never include sensitive information in exception messages,
  exception arguments or logging context.
- Keep internal diagnostic information separate from
  client-facing messages.

#### app/exceptions/handlers.py

`register_exception_handlers(app)` installs the global handlers that
translate exceptions into the standard error envelope. Call it from
`app/core/factory.py`.

- Map base exception categories to HTTP status codes centrally.
- Domain-specific exceptions should inherit the appropriate
  exception category.
- Introduce a new category only when existing categories
  cannot represent the required behavior.
- Convert `RequestValidationError` into field-level messages without
  echoing submitted values.
- Convert Starlette `HTTPException` into the envelope, preserving headers.
- Handle uncaught `Exception` as a logged `500` with a generic message.

Use `UnauthorizedError` for Bearer authentication challenges.
`RateLimitExceededError(retry_after_seconds=30)` adds a Retry-After header.
Omit the delay if unknown. `UnprocessableEntityError` represents a semantic
rejection distinct from automatic request validation. Use `ExternalServiceError`
for a bad upstream response and `ServiceUnavailableError` for temporary outages.

Keep public validation text in `app/exceptions/validation_messages.py`.
Unknown types receive a generic message. Never interpolate raw error input,
context or exception text.

### app/middleware/

Cross-cutting HTTP request and response behavior.

Examples:

- Request ID generation.
- Request logging.
- Response timing.
- Security headers.
- Request context management.

Middleware should remain lightweight.

Avoid domain-specific business logic and unnecessary database
operations inside middleware.

### app/integrations/

Communication with external systems and third-party APIs.

Responsibilities:

- External API clients.
- External request and response schemas.
- Integration-specific exceptions.
- Authentication with external services.
- Timeouts and appropriate retry policies.
- Translation of external responses into application data.

Organize complex integrations into dedicated subpackages.

Example:

    integrations/
        provider/
            __init__.py
            client.py
            schemas.py
            exceptions.py

Keep external API contracts isolated from public application
schemas and business logic.

Ensure retries are safe for the operation being performed.

### app/jobs/

Background and asynchronous task processing.

Responsibilities:

- Execute queued tasks.
- Resolve task-specific dependencies.
- Delegate business operations to services.
- Handle retries and task failures.

Keep jobs thin and independently executable.

Design jobs to tolerate duplicate execution where applicable.

Prefer passing identifiers and serializable payloads to jobs.
Avoid passing ORM instances or active database sessions.

### app/commands/

Command-line operations that can be executed manually or
triggered by a scheduler.

Examples:

- Database seeding.
- Data synchronization.
- Report generation.
- Cleanup operations.
- Reconciliation processes.
- Dispatching background jobs.

Commands should handle CLI arguments, execution orchestration
and output.

Delegate business logic to services.

Commands may execute services directly or dispatch background jobs.

Structure each command module in two parts:

- `async def run(settings: Settings, *providers: Provider)` opens
  `create_container(settings, *providers)`, enters a `Scope.REQUEST`
  scope, resolves the service and returns its result. The scope gives the
  command one session, exactly like an HTTP request.
- `main()` reads `get_settings()`, applies environment guards, calls
  `run(settings)` and prints output. Run it with
  `uv run python -m app.commands.<module>`.

Seed and fixture data goes through a dedicated service that owns its
transaction. Never relax the rules of normal services to create fixture
states. Demo seeders refuse to run outside `APP_ENV=local`.

### tests/

Automated tests and shared testing infrastructure.

#### tests/unit/

Test individual functions, classes and business rules in isolation.

Avoid unnecessary external dependencies. A test that sends an HTTP request
through `client` or `db_client` is a feature test, even when it needs no
database, so place it in `tests/feature/`.

#### tests/integration/

Test interactions between components, including database queries,
repositories and external integration adapters.

Tests that need PostgreSQL use the `db_session`, `db_client` and
`db_app` fixtures from `tests/postgres.py` and are marked with
`pytest.mark.anyio`. They are skipped unless `RUN_POSTGRES_TESTS=1`,
which only `bash scripts/test-postgres.sh` sets inside a
network-isolated container. Never build database test settings from
`get_settings()`, `.env` or the `settings` fixture.
See docs/database-tests.md.

Test a command through its `run(db_settings, session_factory_provider(db_sessions))`
function. `session_factory_provider` from `tests/postgres.py` is the same
override `db_app` uses, so the command's session joins the test transaction
and is rolled back. Test `main()` separately in `tests/unit/` by replacing
`get_settings` and `run`.

#### tests/feature/

Test complete application behavior through HTTP endpoints.

Cover successful operations, validation failures, authentication,
authorization and relevant error scenarios.

#### tests/factories/

Reusable test data factories and object builders.

#### tests/conftest.py

Define shared pytest fixtures for settings and the HTTP client, and
register the PostgreSQL fixtures from `tests/postgres.py` with
`pytest_plugins`. Feature tests must run on a fresh checkout without
a local `.env`.

- Use a function-scoped `settings` fixture. `clean_environment`
  temporarily clears matching environment variables with `monkeypatch`.
  `database_environment` then sets placeholder `DB_DATABASE`,
  `DB_USERNAME` and `DB_PASSWORD`. Depend on `database_environment` in
  any test that constructs `Settings` without a dotenv file that
  supplies them. The placeholders only satisfy required settings.
  Database-free tests must not run queries.
- Pass `_env_file=None`, `Environment.TESTING` and a test URL explicitly.
  Disabling dotenv loading alone still allows system environment variables.
- Have the `client` fixture call `create_app(settings)` directly. Import
  the factory from `app.core.factory` to avoid initializing `app.main`.
- Yield the client inside `with TestClient(application)` so startup
  and shutdown run for each test.
- Inject Settings through Dishka to receive the exact fixture settings.
  Override Dishka providers at app construction; the PostgreSQL fixture
  substitutes the APP-scoped session factory so requests retain the
  normal REQUEST-scoped session lifecycle and use isolated savepoints.
- Test scope identity, cleanup after errors, and uncommitted rollback
  when modifying dependency infrastructure.

When testing configuration loading itself, select the environment
variables and dotenv file explicitly. Clear the `get_settings` cache
before and after tests that exercise the cached loader.

### alembic/

Database migration configuration and versioned migrations.

All persistent database schema changes should be represented
by migrations.

Review autogenerated migrations before applying them.

- Register models as described under `app/models/`.
- Online commands connect through `get_settings()`. Callers that already
  hold a verified connection pass it as `config.attributes["connection"]`.
  The PostgreSQL test fixture depends on that branch in `alembic/env.py`.
- Run migrations as a separate deployment step, not during API startup.
- Keep a single migration head. The PostgreSQL suite upgrades to head
  and runs `alembic check`, so a model change without a revision fails it.

See docs/migrations.md.

### docker/

Container-specific configuration and supporting files.

Keep application business logic outside this directory.

### scripts/

Development, build, deployment and automation scripts.

Use app/commands/ for application-level CLI operations.

Use scripts/ for operational and development tooling.

`scripts/test-postgres.sh` runs the full suite in isolated containers,
and CI runs the same script. It copies only `pyproject.toml`, `uv.lock`,
`alembic.ini`, `.env.example` and the `.py`, `.mako` and `.gitkeep`
files under `app/`, `tests/` and `alembic/` into the test image. Extend
that list when code or tests need other files. Never copy `.env` or
credentials.

### docs/

Technical documentation, architectural decisions,
development procedures and operational guides.

### .github/

GitHub-specific configuration.

Examples:

- CI/CD workflows.
- Pull request templates.
- Repository automation.

### .claude/

Shared AI-assisted development instructions and configuration.

Keep project-wide instructions in CLAUDE.md.

Organize specialized development conventions into focused files
under rules/.

Keep personal settings and sensitive credentials outside
version control.

## Dependency Flow

Typical HTTP operation:

    Router -> Service -> Repository -> Database

External API operation:

    Router -> Service -> Integration -> External API

Background operation:

    Job -> Service -> Repository / Integration

CLI operation:

    Command -> Service / Job

These flows are guidelines. Avoid introducing intermediate
layers that provide no meaningful responsibility.

## Architectural Boundaries

- Keep imports one-way from the entry point to the factory to routers.
- Keep shared settings independent of the factory and routers.
- Routers may depend on services, schemas and dependencies.
- Services may depend on repositories, models, DTOs,
  integrations and other services.
- Repositories may depend on models and database infrastructure.
- Models should remain independent of routers and services.
- Integrations should remain independent of routers.
- Jobs and commands should reuse application services.
- Avoid circular dependencies.
- Keep transaction ownership explicit.
- Keep HTTP-specific concerns at the application boundary.
- Avoid duplicating business logic across layers.

## Introducing New Components

Before creating a new abstraction, consider:

- Does an existing component already solve this problem?
- Does the new component have a clear responsibility?
- Does it improve readability, testability or maintainability?
- Is there a concrete requirement for it?

Do not create a repository, service, DTO, interface or base
class solely to satisfy an architectural pattern.
