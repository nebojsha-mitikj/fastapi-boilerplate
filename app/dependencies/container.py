from dishka import AsyncContainer, Provider, Scope, from_context, make_async_container
from dishka.integrations.fastapi import FastapiProvider

from app.core.config import Settings
from app.dependencies.database import DatabaseProvider


class SettingsProvider(Provider):
    settings = from_context(Settings, scope=Scope.APP)


def create_container(settings: Settings, *providers: Provider) -> AsyncContainer:
    return make_async_container(
        SettingsProvider(),
        DatabaseProvider(),
        FastapiProvider(),
        *providers,
        context={Settings: settings},
    )
