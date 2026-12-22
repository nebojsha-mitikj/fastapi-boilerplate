from enum import StrEnum

from sqlalchemy import Enum


def enum_values(members: type[StrEnum]) -> list[str]:
    return [member.value for member in members]


def string_enum[E: StrEnum](enum_class: type[E], *, name: str) -> Enum:
    """Store StrEnum values in VARCHAR with a CHECK constraint named after name."""
    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        values_callable=enum_values,
    )
