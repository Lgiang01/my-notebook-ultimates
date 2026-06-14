from fastapi.testclient import TestClient

from api.main import create_app
from my_notebook.config import Settings


def make_settings(**overrides: str) -> Settings:
    env = {
        "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy",
        **overrides,
    }
    return Settings.from_env(env)


def test_health_endpoint_is_public() -> None:
    app = create_app(settings=make_settings(MY_NOTEBOOK_PASSWORD="secret"))

    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_config_endpoint_hides_secrets() -> None:
    app = create_app(
        settings=make_settings(
            MY_NOTEBOOK_PASSWORD="do-not-leak",
            SURREAL_PASSWORD="root-secret",
        )
    )

    response = TestClient(app).get("/api/config")

    assert response.status_code == 200
    body = response.json()
    assert body["provider_mode"] == "local"
    assert "do-not-leak" not in str(body)
    assert "root-secret" not in str(body)


def test_protected_route_requires_bearer_password_when_enabled() -> None:
    app = create_app(settings=make_settings(MY_NOTEBOOK_PASSWORD="secret"))

    response = TestClient(app).get("/api/privacy/status")

    assert response.status_code == 401
    assert response.json() == {"detail": "Missing authorization header"}


def test_protected_route_accepts_valid_bearer_password() -> None:
    app = create_app(settings=make_settings(MY_NOTEBOOK_PASSWORD="secret"))

    response = TestClient(app).get(
        "/api/privacy/status",
        headers={"Authorization": "Bearer secret"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ready_reports_database_unavailable_without_leaking_settings() -> None:
    async def failing_probe(_settings: Settings) -> None:
        raise RuntimeError("connection refused for root-secret")

    app = create_app(
        settings=make_settings(SURREAL_PASSWORD="root-secret"),
        database_probe=failing_probe,
    )

    response = TestClient(app).get("/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["checks"]["database"]["status"] == "unavailable"
    assert "root-secret" not in str(body)
