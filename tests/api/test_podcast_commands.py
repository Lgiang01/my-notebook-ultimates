from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from commands.podcast_commands import (
    PodcastGenerationInput,
    generate_podcast_command,
)


@pytest.mark.asyncio
@patch("commands.podcast_commands.Episode")
@patch("commands.podcast_commands.repo_query", new_callable=AsyncMock)
async def test_generate_podcast_command_creates_local_episode(mock_query, mock_episode_cls):
    mock_query.side_effect = [
        [
            {
                "id": "episode_profile:standard",
                "name": "Standard Episode",
                "default_briefing": "Discuss the sources",
            }
        ],
        [
            {
                "id": "speaker_profile:standard",
                "name": "Standard Speakers",
                "speakers": [{"name": "Narrator"}],
            }
        ],
    ]

    episode = MagicMock()
    episode.id = "episode:123"
    episode.transcript = {"transcript": [{"speaker": "Narrator", "dialogue": "Body"}]}
    episode.outline = {"segments": [{"name": "Local briefing"}]}
    episode.save = AsyncMock()
    mock_episode_cls.return_value = episode

    result = await generate_podcast_command(
        PodcastGenerationInput(
            episode_profile="Standard Episode",
            speaker_profile="Standard Speakers",
            episode_name="Weekly Briefing",
            content="Body",
            briefing_suffix="Short",
        )
    )

    assert result.success is True
    assert result.episode_id == "episode:123"
    assert result.transcript == episode.transcript
    assert result.outline == episode.outline
    episode.save.assert_awaited_once()

    mock_episode_cls.assert_called_once()
    kwargs = mock_episode_cls.call_args.kwargs
    assert kwargs["name"] == "Weekly Briefing"
    assert kwargs["briefing"] == "Discuss the sources\n\nAdditional instructions: Short"
    assert kwargs["content"] == "Body"


@pytest.mark.asyncio
@patch("commands.podcast_commands.repo_query", new_callable=AsyncMock)
async def test_generate_podcast_command_requires_episode_profile(mock_query):
    mock_query.return_value = []

    with pytest.raises(ValueError, match="Episode profile 'Missing' not found"):
        await generate_podcast_command(
            PodcastGenerationInput(
                episode_profile="Missing",
                speaker_profile="Standard Speakers",
                episode_name="Weekly Briefing",
                content="Body",
            )
        )
