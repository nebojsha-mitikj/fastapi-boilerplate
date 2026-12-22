from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

ProjectName = Annotated[str, Field(min_length=1, max_length=100)]
ProjectDescription = Annotated[str | None, Field(max_length=2000)]


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: ProjectName
    description: ProjectDescription = None


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: ProjectName
    description: ProjectDescription


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime
