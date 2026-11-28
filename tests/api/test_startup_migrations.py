from unittest.mock import AsyncMock

import pytest

from api.main import create_app
from my_notebook.config import Settings


@pytest.mark.asyncio
async def test_lifespan_applies_migrations_before_serving() -> None:
    settings = Settings.from_env(
        {"MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy"}
    )
    migration_runner = AsyncMock(return_value=None)
    app = create_app(settings=settings, migration_runner=migration_runner)

    async with app.router.lifespan_context(app):
        migration_runner.assert_awaited_once_with(settings)
