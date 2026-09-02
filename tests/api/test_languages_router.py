from fastapi.testclient import TestClient

from api.main import create_app
from my_notebook.config import Settings


def make_settings(**overrides: str) -> Settings:
    env = {
        "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy-and-strength",
        **overrides,
    }
    return Settings.from_env(env)


app = create_app(settings=make_settings())
client = TestClient(app)


def test_list_languages_returns_sorted_bcp47_codes():
    response = client.get("/api/languages")

    assert response.status_code == 200
    data = response.json()
    assert len(data) > 100
    assert data == sorted(data, key=lambda item: item["name"])

    codes = {item["code"] for item in data}
    assert "en-US" in codes
    assert "vi-VN" in codes
    assert "en-GB" in codes
