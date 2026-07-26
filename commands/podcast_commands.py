import time
from typing import Optional

from loguru import logger
from surreal_commands import CommandInput, CommandOutput, command

from my_notebook.database.repository import ensure_record_id, repo_query
from my_notebook.domain.podcast import Episode


class PodcastGenerationInput(CommandInput):
    episode_profile: str
    speaker_profile: str
    episode_name: str
    content: str
    briefing_suffix: Optional[str] = None


class PodcastGenerationOutput(CommandOutput):
    success: bool
    episode_id: Optional[str] = None
    audio_file_path: Optional[str] = None
    transcript: Optional[dict] = None
    outline: Optional[dict] = None
    processing_time: float
    error_message: Optional[str] = None


@command("generate_podcast", app="my_notebook", retry={"max_attempts": 1})
async def generate_podcast_command(
    input_data: PodcastGenerationInput,
) -> PodcastGenerationOutput:
    """
    Create a local podcast episode from existing episode/speaker profiles.

    Upstream Open Notebook uses the external podcast-creator package here. My Notebook keeps
    this command local-first: it persists an episode and stores the supplied content, while
    audio generation remains an explicit local follow-up endpoint.
    """
    start_time = time.time()

    try:
        episode_profiles = await repo_query(
            "SELECT * FROM episode_profile WHERE name = $name LIMIT 1",
            {"name": input_data.episode_profile},
        )
        if not episode_profiles:
            raise ValueError(
                f"Episode profile '{input_data.episode_profile}' not found"
            )
        episode_profile = episode_profiles[0]

        speaker_profiles = await repo_query(
            "SELECT * FROM speaker_profile WHERE name = $name LIMIT 1",
            {"name": input_data.speaker_profile},
        )
        if not speaker_profiles:
            raise ValueError(
                f"Speaker profile '{input_data.speaker_profile}' not found"
            )
        speaker_profile = speaker_profiles[0]

        briefing = episode_profile.get("default_briefing") or "Discuss the provided context."
        if input_data.briefing_suffix:
            briefing = f"{briefing}\n\nAdditional instructions: {input_data.briefing_suffix}"

        episode = Episode(
            name=input_data.episode_name,
            briefing=briefing,
            episode_profile=episode_profile,
            speaker_profile=speaker_profile,
            command=(
                ensure_record_id(input_data.execution_context.command_id)
                if input_data.execution_context
                else None
            ),
            content=input_data.content,
            transcript={
                "transcript": [
                    {
                        "speaker": "Narrator",
                        "dialogue": input_data.content,
                    }
                ]
            },
            outline={
                "segments": [
                    {
                        "name": "Local briefing",
                        "description": "Generated from supplied local content.",
                    }
                ]
            },
            audio_file=None,
        )
        await episode.save()

        processing_time = time.time() - start_time
        logger.info(
            f"Created local podcast episode {episode.id} in {processing_time:.2f}s"
        )

        return PodcastGenerationOutput(
            success=True,
            episode_id=str(episode.id),
            transcript=episode.transcript,
            outline=episode.outline,
            processing_time=processing_time,
        )
    except ValueError:
        raise
    except Exception as e:
        logger.error(f"Podcast generation command failed: {e}")
        raise
