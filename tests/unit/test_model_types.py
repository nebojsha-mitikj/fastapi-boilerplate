from enum import StrEnum

import pytest
from sqlalchemy import Column, Integer, MetaData, Table
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.models.base import Base
from app.models.types import string_enum


class Colour(StrEnum):
    RED = "red"
    LIGHT_BLUE = "light-blue"


def build_table() -> Table:
    # A separate MetaData keeps the probe table out of Base.metadata and Alembic.
    metadata = MetaData(naming_convention=Base.metadata.naming_convention)
    return Table(
        "items",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("colour", string_enum(Colour, name="colour"), nullable=False),
    )


def test_string_enum_ddl_stores_values_with_named_check() -> None:
    ddl = str(CreateTable(build_table()).compile(dialect=postgresql.dialect()))

    assert "colour VARCHAR(10) NOT NULL" in ddl
    assert "CONSTRAINT ck_items_colour CHECK (colour IN ('red', 'light-blue'))" in ddl
    assert "LIGHT_BLUE" not in ddl


def test_string_enum_converts_values_and_rejects_member_names() -> None:
    enum_type = build_table().c.colour.type
    dialect = postgresql.dialect()
    bind = enum_type.bind_processor(dialect)
    result = enum_type.result_processor(dialect, None)
    assert bind is not None
    assert result is not None

    assert bind(Colour.LIGHT_BLUE) == "light-blue"
    assert bind("light-blue") == "light-blue"
    assert result("light-blue") is Colour.LIGHT_BLUE
    with pytest.raises(LookupError):
        bind("LIGHT_BLUE")
