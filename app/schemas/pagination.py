from typing import Self

from pydantic import BaseModel, ConfigDict, Field


class PaginationParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1, le=1_000_000)
    per_page: int = Field(default=20, ge=1, le=100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.per_page


class PaginationMeta(BaseModel):
    page: int
    per_page: int
    total: int = Field(ge=0)
    total_pages: int = Field(ge=0)


class Page[T](BaseModel):
    data: list[T]
    meta: PaginationMeta

    @classmethod
    def from_items(cls, items: list[T], total: int, params: PaginationParams) -> Self:
        return cls.model_validate(
            {
                "data": items,
                "meta": PaginationMeta(
                    page=params.page,
                    per_page=params.per_page,
                    total=total,
                    total_pages=(total + params.per_page - 1) // params.per_page,
                ),
            }
        )
