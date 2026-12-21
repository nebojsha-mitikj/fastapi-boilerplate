import pytest
from pydantic import ValidationError

from app.schemas.pagination import Page, PaginationParams


def test_pagination_defaults() -> None:
    params = PaginationParams()

    assert params.page == 1
    assert params.per_page == 20
    assert params.offset == 0


@pytest.mark.parametrize(
    ("page", "per_page", "offset"),
    [(2, 20, 20), (3, 5, 10), (1_000_000, 100, 99_999_900)],
)
def test_pagination_offset(page: int, per_page: int, offset: int) -> None:
    assert PaginationParams(page=page, per_page=per_page).offset == offset


@pytest.mark.parametrize(
    "config",
    [
        {"page": 0},
        {"page": 1_000_001},
        {"per_page": 0},
        {"per_page": 101},
        {"unknown": 1},
    ],
)
def test_invalid_pagination(config: dict[str, int]) -> None:
    with pytest.raises(ValidationError):
        PaginationParams.model_validate(config)


@pytest.mark.parametrize(
    ("total", "page", "items", "total_pages"),
    [(0, 1, [], 0), (10, 1, [1, 2, 3, 4, 5], 2), (11, 3, [11], 3), (11, 4, [], 3)],
)
def test_page_metadata(
    total: int, page: int, items: list[int], total_pages: int
) -> None:
    params = PaginationParams(page=page, per_page=5)
    result = Page[int].from_items(items, total, params)

    assert result.model_dump() == {
        "data": items,
        "meta": {
            "page": page,
            "per_page": 5,
            "total": total,
            "total_pages": total_pages,
        },
    }
