from dishka import AsyncContainer, Provider, Scope, from_context, make_async_container
from dishka.integrations.fastapi import FastapiProvider

from app.core.config import Settings
from app.dependencies.database import DatabaseProvider
from app.dependencies.task_management import TaskManagementProvider


class SettingsProvider(Provider):
    settings = from_context(Settings, scope=Scope.APP)


def create_container(settings: Settings, *providers: Provider) -> AsyncContainer:
    return make_async_container(
        SettingsProvider(),
        DatabaseProvider(),
        FastapiProvider(),
        TaskManagementProvider(),
        *providers,
        context={Settings: settings},
    )
