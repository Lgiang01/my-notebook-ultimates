from fastapi.testclient import TestClient
from fastapi.responses import Response
from unittest.mock import AsyncMock, patch
import pytest

from api.main import create_app
from my_notebook.config import Settings

def make_settings(**overrides: str) -> Settings:
    env = {
        "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy",
        **overrides,
    }
    return Settings.from_env(env)

app = create_app(settings=make_settings())
client = TestClient(app)

# 1. Test GET /api/podcast/profiles
@patch("api.routers.podcast.get_podcast_profiles", new_callable=AsyncMock)
def test_get_profiles_success(mock_get_profiles):
    mock_get_profiles.return_value = {
        "episode_profiles": [
            {
                "id": "episode_profile:test_ep_prof",
                "name": "Standard Episode",
                "speaker_config": "Standard Speakers"
            }
        ],
        "speaker_profiles": [
            {
                "id": "speaker_profile:test_sp_prof",
                "name": "Standard Speakers",
                "speakers": []
            }
        ]
    }
    
    response = client.get("/api/podcast/profiles")
    assert response.status_code == 200
    data = response.json()
    assert "episode_profiles" in data
    assert "speaker_profiles" in data
    assert len(data["episode_profiles"]) == 1
    assert data["episode_profiles"][0]["name"] == "Standard Episode"
    mock_get_profiles.assert_called_once()

@patch("api.routers.podcast.get_podcast_profiles", new_callable=AsyncMock)
def test_get_profiles_failure(mock_get_profiles):
    mock_get_profiles.side_effect = Exception("Database connection failed")
    
    response = client.get("/api/podcast/profiles")
    assert response.status_code == 500
    assert response.json()["detail"] == "Database connection failed"
    mock_get_profiles.assert_called_once()


# 2. Test GET /api/podcast/episodes
@patch("api.routers.podcast.list_episodes", new_callable=AsyncMock)
def test_get_episodes_success(mock_list_episodes):
    mock_list_episodes.return_value = [
        {
            "id": "episode:test_ep_1",
            "name": "Podcast - Test - 13/06/2026",
            "briefing": "Mock briefing"
        }
    ]
    
    response = client.get("/api/podcast/episodes")
    assert response.status_code == 200
    data = response.json()
    assert "episodes" in data
    assert len(data["episodes"]) == 1
    assert data["episodes"][0]["id"] == "episode:test_ep_1"
    mock_list_episodes.assert_called_once()

@patch("api.routers.podcast.list_episodes", new_callable=AsyncMock)
def test_get_episodes_failure(mock_list_episodes):
    mock_list_episodes.side_effect = Exception("Failed to list episodes")
    
    response = client.get("/api/podcast/episodes")
    assert response.status_code == 500
    assert response.json()["detail"] == "Failed to list episodes"
    mock_list_episodes.assert_called_once()


# 3. Test POST /api/podcast/episodes
@patch("api.routers.podcast.create_podcast_episode", new_callable=AsyncMock)
def test_create_episode_success(mock_create_episode):
    class MockEpisode:
        id = "episode:test_ep_1"
        name = "Podcast - Test - 13/06/2026"
        briefing = "Test briefing"
        
    mock_create_episode.return_value = MockEpisode()
    
    payload = {
        "profile_id": "episode_profile:test_ep_prof",
        "briefing": "Test briefing",
        "context_pack_id": "context_pack:test_pack"
    }
    
    response = client.post("/api/podcast/episodes", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["episode_id"] == "episode:test_ep_1"
    assert data["name"] == "Podcast - Test - 13/06/2026"
    assert data["briefing"] == "Test briefing"
    mock_create_episode.assert_called_once_with(
        profile_id="episode_profile:test_ep_prof",
        briefing="Test briefing",
        context_pack_id="context_pack:test_pack"
    )

@patch("api.routers.podcast.create_podcast_episode", new_callable=AsyncMock)
def test_create_episode_value_error(mock_create_episode):
    mock_create_episode.side_effect = ValueError("Episode profile not found")
    
    payload = {
        "profile_id": "episode_profile:invalid",
        "briefing": "Test briefing"
    }
    
    response = client.post("/api/podcast/episodes", json=payload)
    assert response.status_code == 400
    assert response.json()["detail"] == "Episode profile not found"
    mock_create_episode.assert_called_once_with(
        profile_id="episode_profile:invalid",
        briefing="Test briefing",
        context_pack_id=None
    )

@patch("api.routers.podcast.create_podcast_episode", new_callable=AsyncMock)
def test_create_episode_failure(mock_create_episode):
    mock_create_episode.side_effect = Exception("Unexpected error")
    
    payload = {
        "profile_id": "episode_profile:test_ep_prof"
    }
    
    response = client.post("/api/podcast/episodes", json=payload)
    assert response.status_code == 500
    assert response.json()["detail"] == "Unexpected error"


# 4. Test GET /api/podcast/episodes/{id}
@patch("api.routers.podcast.get_episode_detail", new_callable=AsyncMock)
def test_get_episode_detail_success(mock_get_detail):
    mock_get_detail.return_value = {
        "id": "episode:test_ep_1",
        "name": "Podcast - Test - 13/06/2026",
        "briefing": "Mock briefing",
        "content": "Test content transcript",
        "audio_file": None
    }
    
    response = client.get("/api/podcast/episodes/episode:test_ep_1")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "episode:test_ep_1"
    assert data["content"] == "Test content transcript"
    mock_get_detail.assert_called_once_with("episode:test_ep_1")

@patch("api.routers.podcast.get_episode_detail", new_callable=AsyncMock)
def test_get_episode_detail_not_found(mock_get_detail):
    mock_get_detail.side_effect = ValueError("Episode not found")
    
    response = client.get("/api/podcast/episodes/episode:invalid")
    assert response.status_code == 404
    assert response.json()["detail"] == "Episode not found"
    mock_get_detail.assert_called_once_with("episode:invalid")

@patch("api.routers.podcast.get_episode_detail", new_callable=AsyncMock)
def test_get_episode_detail_failure(mock_get_detail):
    mock_get_detail.side_effect = Exception("Failed to query DB")
    
    response = client.get("/api/podcast/episodes/episode:test_ep_1")
    assert response.status_code == 500
    assert response.json()["detail"] == "Failed to query DB"


# 5. Test POST /api/podcast/episodes/{id}/generate-audio
@patch("api.routers.podcast.generate_episode_audio", new_callable=AsyncMock)
def test_generate_audio_success(mock_generate_audio):
    mock_generate_audio.return_value = {
        "status": "success",
        "audio_file": "./data/podcasts/episode_test_ep_1.mp3"
    }
    
    response = client.post("/api/podcast/episodes/episode:test_ep_1/generate-audio")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["audio_file"] == "./data/podcasts/episode_test_ep_1.mp3"
    mock_generate_audio.assert_called_once_with("episode:test_ep_1")

@patch("api.routers.podcast.generate_episode_audio", new_callable=AsyncMock)
def test_generate_audio_value_error(mock_generate_audio):
    mock_generate_audio.side_effect = ValueError("No transcript generated yet")
    
    response = client.post("/api/podcast/episodes/episode:test_ep_1/generate-audio")
    assert response.status_code == 400
    assert response.json()["detail"] == "No transcript generated yet"
    mock_generate_audio.assert_called_once_with("episode:test_ep_1")

@patch("api.routers.podcast.generate_episode_audio", new_callable=AsyncMock)
def test_generate_audio_failure(mock_generate_audio):
    mock_generate_audio.side_effect = Exception("TTS system error")
    
    response = client.post("/api/podcast/episodes/episode:test_ep_1/generate-audio")
    assert response.status_code == 500
    assert response.json()["detail"] == "TTS system error"


# 6. Test GET /api/podcast/episodes/{id}/audio
@patch("api.routers.podcast.get_episode_audio_file")
@patch("api.routers.podcast.get_episode_detail", new_callable=AsyncMock)
def test_get_audio_success(mock_get_detail, mock_get_audio_file):
    mock_get_detail.return_value = {
        "id": "episode:test_ep_1",
        "audio_file": "./data/podcasts/episode_test_ep_1.mp3"
    }
    
    # Return a mocked response to avoid actual file system operation in test response rendering
    mock_get_audio_file.return_value = Response(content=b"dummy audio data", media_type="audio/mpeg")
    
    response = client.get("/api/podcast/episodes/episode:test_ep_1/audio")
    assert response.status_code == 200
    assert response.content == b"dummy audio data"
    assert response.headers["content-type"] == "audio/mpeg"
    mock_get_detail.assert_called_once_with("episode:test_ep_1")
    mock_get_audio_file.assert_called_once_with("episode:test_ep_1")

@patch("api.routers.podcast.get_episode_detail", new_callable=AsyncMock)
def test_get_audio_not_found(mock_get_detail):
    mock_get_detail.side_effect = ValueError("Episode not found")
    
    response = client.get("/api/podcast/episodes/episode:invalid/audio")
    assert response.status_code == 404
    assert response.json()["detail"] == "Episode not found"
    mock_get_detail.assert_called_once_with("episode:invalid")

@patch("api.routers.podcast.get_episode_detail", new_callable=AsyncMock)
def test_get_audio_failure(mock_get_detail):
    mock_get_detail.side_effect = Exception("Unexpected error")
    
    response = client.get("/api/podcast/episodes/episode:test_ep_1/audio")
    assert response.status_code == 500
    assert response.json()["detail"] == "Unexpected error"
