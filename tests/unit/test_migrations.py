from io import StringIO
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    MetaData,
    Table,
    UniqueConstraint,
)

from app.models import Base

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def test_constraint_and_index_names() -> None:
    metadata = MetaData(naming_convention=Base.metadata.naming_convention)
    Table("projects", metadata, Column("id", Integer, primary_key=True))
    tasks = Table(
        "tasks",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("project_id", ForeignKey("projects.id"), index=True),
        Column("position", Integer),
        UniqueConstraint("project_id", "position"),
        CheckConstraint("position > 0", name="positive_position"),
    )

    assert {constraint.name for constraint in tasks.constraints} == {
        "pk_tasks",
        "fk_tasks_project_id_projects",
        "uq_tasks_project_id_position",
        "ck_tasks_positive_position",
    }
    assert {index.name for index in tasks.indexes} == {"ix_tasks_project_id"}


def test_migrations_have_at_most_one_head() -> None:
    scripts = ScriptDirectory.from_config(Config(ALEMBIC_INI))
    heads = scripts.get_heads()

    assert len(heads) <= 1, f"Multiple migration heads: {heads}"


def test_migrations_render_offline(
    clean_environment: None,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    output = StringIO()
    config = Config(ALEMBIC_INI, output_buffer=output)

    command.upgrade(config, "head", sql=True)

    sql = output.getvalue()
    assert "BEGIN;" in sql
    assert "COMMIT;" in sql
