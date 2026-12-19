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

Application entry point.

Responsibilities:

- FastAPI application initialization.
- Application lifecycle management.
- Router registration.
- Middleware registration.
- Global exception handler registration.

Keep this module focused on application composition.
Avoid business logic and database queries.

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

### app/routers/v1/

Version 1 of the public API.

Organize routers by domain or resource.

Examples:

- users.py
- surveys.py
- payouts.py

Use APIRouter to group related endpoints.

Centralize API version prefixes during router registration.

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

Avoid HTTP-specific logic, external API communication and
application workflow orchestration.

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
FastAPI-specific dependency injection.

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

- UserStatus
- TransactionType
- PayoutStatus
- FileType

Use enums for fixed sets of meaningful values shared across
application layers.

Prefer StrEnum for string-based enumerations where appropriate.

Avoid scattering magic strings throughout the application.

### app/dependencies/

FastAPI dependency injection.

Responsibilities:

- Request-scoped database sessions.
- Authenticated user resolution.
- Authentication requirements.
- Authorization dependencies.
- Service initialization.
- Shared request dependencies.

Use FastAPI Depends where appropriate.

Keep business logic inside services.

Application services should receive resolved dependencies rather
than resolving FastAPI dependencies themselves.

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

### tests/

Automated tests and shared testing infrastructure.

#### tests/unit/

Test individual functions, classes and business rules in isolation.

Avoid unnecessary external dependencies.

#### tests/integration/

Test interactions between components, including database queries,
repositories and external integration adapters.

#### tests/feature/

Test complete application behavior through HTTP endpoints.

Cover successful operations, validation failures, authentication,
authorization and relevant error scenarios.

#### tests/factories/

Reusable test data factories and object builders.

#### tests/conftest.py

Shared pytest fixtures and testing configuration.

### alembic/

Database migration configuration and versioned migrations.

Introduce this directory when Alembic is initialized.

All persistent database schema changes should be represented
by migrations.

Review autogenerated migrations before applying them.

### docker/

Container-specific configuration and supporting files.

Keep application business logic outside this directory.

### scripts/

Development, build, deployment and automation scripts.

Use app/commands/ for application-level CLI operations.

Use scripts/ for operational and development tooling.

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