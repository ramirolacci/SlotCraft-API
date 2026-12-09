from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


def get_test_settings() -> Settings:
    return Settings(
        app_name="SlotCraft API",
        app_version="0.1.0",
        environment="test",
        debug=False,
    )


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    test_settings = get_test_settings()
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = get_test_settings

    with TestClient(app) as test_client:
        yield test_client
