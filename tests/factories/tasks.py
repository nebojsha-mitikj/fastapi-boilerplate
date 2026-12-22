from app.enums.task_priority import TaskPriority
from app.enums.task_status import TaskStatus
from app.models import Project, Task


def build_task(
    project: Project,
    title: str = "Review brief",
    *,
    priority: TaskPriority = TaskPriority.NORMAL,
    status: TaskStatus = TaskStatus.TODO,
) -> Task:
    return Task(project=project, title=title, priority=priority, status=status)
