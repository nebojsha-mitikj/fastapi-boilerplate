from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.enums.task_priority import TaskPriority
from app.enums.task_status import TaskStatus
from app.models.base import Base
from app.models.mixins import TimestampMixin
from app.models.types import string_enum

if TYPE_CHECKING:
    from app.models.project import Project


class Task(TimestampMixin, Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), index=True
    )
    project: Mapped[Project] = relationship(back_populates="tasks", lazy="raise")
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None]
    status: Mapped[TaskStatus] = mapped_column(
        string_enum(TaskStatus, name="status"),
        default=TaskStatus.TODO,
    )
    priority: Mapped[TaskPriority] = mapped_column(
        string_enum(TaskPriority, name="priority"),
        default=TaskPriority.NORMAL,
    )
