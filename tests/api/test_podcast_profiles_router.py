from unittest.mock import AsyncMock, MagicMock, patch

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


def make_episode_profile(profile_id: str = "episode_profile:123"):
    profile = MagicMock()
    profile.id = profile_id
    profile.name = "Default Episode"
    profile.description = "Episode profile"
    profile.speaker_config = "Default Speakers"
    profile.outline_llm = "model:outline"
    profile.transcript_llm = "model:transcript"
    profile.language = "en-US"
    profile.default_briefing = "Discuss the context"
    profile.num_segments = 5
    profile.save = AsyncMock()
    profile.delete = AsyncMock()
    return profile


def make_speaker_profile(profile_id: str = "speaker_profile:123"):
    profile = MagicMock()
    profile.id = profile_id
    profile.name = "Default Speakers"
    profile.description = "Speaker profile"
    profile.voice_model = "model:tts"
    profile.speakers = [{"name": "Host", "voice_id": "voice-1"}]
    profile.save = AsyncMock()
    profile.delete = AsyncMock()
    return profile


@patch("api.routers.episode_profiles.EpisodeProfile.get_all", new_callable=AsyncMock)
def test_list_episode_profiles(mock_get_all):
    mock_get_all.return_value = [make_episode_profile()]

    response = client.get("/api/episode-profiles")

    assert response.status_code == 200
    assert response.json()[0]["name"] == "Default Episode"
    mock_get_all.assert_awaited_once_with(order_by="name asc")


@patch(
    "api.routers.episode_profiles._get_episode_profile_by_name",
    new_callable=AsyncMock,
)
def test_get_episode_profile_by_name(mock_get_by_name):
    mock_get_by_name.return_value = make_episode_profile()

    response = client.get("/api/episode-profiles/Default%20Episode")

    assert response.status_code == 200
    assert response.json()["speaker_config"] == "Default Speakers"
    mock_get_by_name.assert_awaited_once_with("Default Episode")


@patch("api.routers.episode_profiles.EpisodeProfile")
def test_create_episode_profile(mock_profile_cls):
    profile = make_episode_profile(profile_id="episode_profile:new")
    profile.name = "New Episode"
    mock_profile_cls.return_value = profile

    response = client.post(
        "/api/episode-profiles",
        json={
            "name": "New Episode",
            "description": "Created",
            "speaker_config": "Default Speakers",
            "outline_llm": "model:outline",
            "transcript_llm": "model:transcript",
            "language": "vi-VN",
            "default_briefing": "Discuss Vietnamese sources",
            "num_segments": 4,
        },
    )

    assert response.status_code == 200
    assert response.json()["id"] == "episode_profile:new"
    profile.save.assert_awaited_once()


@patch("api.routers.speaker_profiles.SpeakerProfile.get_all", new_callable=AsyncMock)
def test_list_speaker_profiles(mock_get_all):
    mock_get_all.return_value = [make_speaker_profile()]

    response = client.get("/api/speaker-profiles")

    assert response.status_code == 200
    assert response.json()[0]["name"] == "Default Speakers"
    mock_get_all.assert_awaited_once_with(order_by="name asc")


@patch(
    "api.routers.speaker_profiles._get_speaker_profile_by_name",
    new_callable=AsyncMock,
)
def test_get_speaker_profile_by_name(mock_get_by_name):
    mock_get_by_name.return_value = make_speaker_profile()

    response = client.get("/api/speaker-profiles/Default%20Speakers")

    assert response.status_code == 200
    assert response.json()["speakers"][0]["name"] == "Host"
    mock_get_by_name.assert_awaited_once_with("Default Speakers")


@patch("api.routers.speaker_profiles.SpeakerProfile")
def test_create_speaker_profile(mock_profile_cls):
    profile = make_speaker_profile(profile_id="speaker_profile:new")
    profile.name = "New Speakers"
    mock_profile_cls.return_value = profile

    response = client.post(
        "/api/speaker-profiles",
        json={
            "name": "New Speakers",
            "description": "Created",
            "voice_model": "model:tts",
            "speakers": [{"name": "Host", "voice_id": "voice-1"}],
        },
    )

    assert response.status_code == 200
    assert response.json()["id"] == "speaker_profile:new"
    profile.save.assert_awaited_once()
