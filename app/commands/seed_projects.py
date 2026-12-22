import asyncio

from dishka import Provider, Scope

from app.core.config import Settings, get_settings
from app.dependencies.container import create_container
from app.services.demo_seed_service import DemoSeedService


async def run(settings: Settings, *providers: Provider) -> bool:
    async with (
        create_container(settings, *providers) as container,
        container(scope=Scope.REQUEST) as command_scope,
    ):
        demo_seed_service = await command_scope.get(DemoSeedService)
        return await demo_seed_service.seed()


async def main() -> None:
    settings = get_settings()
    if not settings.is_local:
        raise SystemExit("Demo data is restricted to APP_ENV=local.")
    created = await run(settings)
    print("Demo sprint created." if created else "Demo sprint already exists.")


if __name__ == "__main__":
    asyncio.run(main())
