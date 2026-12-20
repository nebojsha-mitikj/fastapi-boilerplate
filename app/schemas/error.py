from pydantic import BaseModel


class ErrorResponse(BaseModel):
    code: str
    message: str
    errors: dict[str, list[str]] | None = None
