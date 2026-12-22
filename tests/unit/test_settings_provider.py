import pytest
from dishka import make_async_container

from app.core.config import Settings
from app.dependencies.container import SettingsProvider


@pytest.mark.anyio
async def test_settings_provider_is_independent_of_database(settings: Settings) -> None:
    async with make_async_container(
        SettingsProvider(), context={Settings: settings}
    ) as container:
        assert await container.get(Settings) is settings
