import pytest
from dishka import Provider

from app.commands import seed_projects
from app.core.config import Settings
from app.enums.environment import Environment


@pytest.mark.anyio
async def test_main_refuses_outside_local(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def unexpected_run(*args: object) -> bool:
        pytest.fail("The seeder must not open a container outside local")

    monkeypatch.setattr(seed_projects, "get_settings", lambda: settings)
    monkeypatch.setattr(seed_projects, "run", unexpected_run)

    with pytest.raises(SystemExit, match="APP_ENV=local"):
        await seed_projects.main()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("created", "message"),
    [(True, "Demo sprint created."), (False, "Demo sprint already exists.")],
)
async def test_main_runs_with_runtime_settings(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    created: bool,
    message: str,
) -> None:
    local_settings = settings.model_copy(update={"app_env": Environment.LOCAL})
    calls: list[tuple[Settings, tuple[Provider, ...]]] = []

    async def fake_run(run_settings: Settings, *providers: Provider) -> bool:
        calls.append((run_settings, providers))
        return created

    monkeypatch.setattr(seed_projects, "get_settings", lambda: local_settings)
    monkeypatch.setattr(seed_projects, "run", fake_run)

    await seed_projects.main()

    assert calls == [(local_settings, ())]
    assert capsys.readouterr().out == f"{message}\n"
