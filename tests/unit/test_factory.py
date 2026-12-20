import pytest

from app.core.config import Settings
from app.core.factory import create_app


@pytest.mark.parametrize("debug", [False, True])
def test_factory_applies_settings(settings: Settings, debug: bool) -> None:
    config = settings.model_copy(
        update={
            "app_name": "Example API",
            "app_debug": debug,
        },
    )

    application = create_app(config)

    assert application.title == "Example API"
    assert application.debug is debug


def test_factory_creates_independent_apps(settings: Settings) -> None:
    first = create_app(settings)
    second = create_app(settings)

    first.state.marker = "first"

    assert first is not second
    assert not hasattr(second.state, "marker")
