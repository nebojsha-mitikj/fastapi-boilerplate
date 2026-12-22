from app.models import Project


def build_project(name: str = "Pilot") -> Project:
    return Project(name=name)
