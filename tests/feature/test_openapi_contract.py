from fastapi import FastAPI

from app.core.config import Settings
from app.core.factory import create_app
from app.routers.responses import VALIDATION_RESPONSE


def invalid_validation_responses(app: FastAPI) -> list[str]:
    """Report operations that document a 422 without our JSON error model."""
    invalid = []
    for path, path_item in app.openapi()["paths"].items():
        for method, operation in path_item.items():
            if not isinstance(operation, dict):
                continue
            response = operation.get("responses", {}).get("422")
            if response is None:
                continue
            media = response.get("content", {}).get("application/json", {})
            if (
                media.get("schema", {}).get("$ref")
                != "#/components/schemas/ErrorResponse"
            ):
                invalid.append(f"{method.upper()} {path}")
    return invalid


def test_application_validation_responses(settings: Settings) -> None:
    invalid = invalid_validation_responses(create_app(settings))
    assert not invalid, (
        f"Add VALIDATION_RESPONSE to the following operations: {invalid}"
    )


def test_contract_detects_fastapi_default_schema() -> None:
    app = FastAPI()

    @app.get("/probe/{item_id}")
    async def missing_declaration(item_id: int) -> int:
        return item_id

    @app.delete("/probe/{item_id}", responses=VALIDATION_RESPONSE)
    async def explicit_declaration(item_id: int) -> int:
        return item_id

    assert invalid_validation_responses(app) == ["GET /probe/{item_id}"]
