from pathlib import Path
from typing import Any, Dict, Optional
from fastapi import APIRouter, HTTPException
from loguru import logger
from pydantic import BaseModel
from api.command_service import CommandService
from api.podcast_service import (
    PODCASTS_FOLDER,
    get_podcast_profiles,
    create_podcast_episode,
    list_episodes,
    get_episode_detail,
    generate_episode_audio,
    get_episode_audio_file
)
from my_notebook.domain.notebook import Notebook
from my_notebook.domain.podcast import Episode

router = APIRouter()
SAFE_ERROR_DETAIL = "The requested operation could not be completed."

class CreateEpisodeRequest(BaseModel):
    profile_id: str
    briefing: Optional[str] = None
    context_pack_id: Optional[str] = None
    notebook_id: Optional[str] = None

class PodcastGenerationRequest(BaseModel):
    episode_profile: str
    speaker_profile: str
    episode_name: str
    content: Optional[str] = None
    notebook_id: Optional[str] = None
    briefing_suffix: Optional[str] = None

class PodcastGenerationResponse(BaseModel):
    job_id: str
    status: str
    message: str
    episode_profile: str
    episode_name: str

class PodcastJobStatusResponse(BaseModel):
    job_id: str
    status: str
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created: Optional[str] = None
    updated: Optional[str] = None
    progress: Optional[Dict[str, Any]] = None

async def _notebook_content(notebook_id: str) -> str:
    notebook = await Notebook.get(notebook_id)
    parts: list[str] = []

    for source in await notebook.get_sources():
        title = source.title or "Untitled Source"
        text = source.full_text or ""
        if text.strip():
            parts.append(f"Source: {title}\n{text}")

    for note in await notebook.get_notes():
        title = note.title or "Untitled Note"
        text = note.content or ""
        if text.strip():
            parts.append(f"Note: {title}\n{text}")

    return "\n\n---\n\n".join(parts)

@router.post("/generate", response_model=PodcastGenerationResponse)
async def generate_podcast(request: PodcastGenerationRequest):
    try:
        content = request.content
        if not content and request.notebook_id:
            content = await _notebook_content(request.notebook_id)

        if not content or not content.strip():
            raise HTTPException(
                status_code=400,
                detail="Content is required - provide either content or notebook_id",
            )

        command_id = await CommandService.submit_command_job(
            "my_notebook",
            "generate_podcast",
            {
                "episode_profile": request.episode_profile,
                "speaker_profile": request.speaker_profile,
                "episode_name": request.episode_name,
                "content": content,
                "briefing_suffix": request.briefing_suffix,
            },
        )

        return PodcastGenerationResponse(
            job_id=command_id,
            status="submitted",
            message=f"Podcast generation started for episode '{request.episode_name}'",
            episode_profile=request.episode_profile,
            episode_name=request.episode_name,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error submitting podcast generation job: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)

@router.get("/jobs/{job_id}", response_model=PodcastJobStatusResponse)
async def get_podcast_job_status(job_id: str):
    try:
        status_data = await CommandService.get_command_status(job_id)
        return PodcastJobStatusResponse(**status_data)
    except Exception as e:
        logger.error(f"Error fetching podcast job status: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)

def _profile_name(profile: Any) -> Optional[str]:
    return profile.get("name") if isinstance(profile, dict) else None

def _safe_audio_path(audio_file: Optional[str]) -> Optional[Path]:
    if not audio_file:
        return None

    audio_path = Path(audio_file).expanduser().resolve()
    podcasts_root = Path(PODCASTS_FOLDER).resolve()
    try:
        audio_path.relative_to(podcasts_root)
    except ValueError:
        logger.warning("Skipping podcast audio deletion outside podcast folder")
        return None

    return audio_path

@router.post("/episodes/{id}/retry")
async def retry_episode(id: str):
    try:
        detail = await get_episode_detail(id)
        command_id = detail.get("command")
        if not command_id:
            raise HTTPException(
                status_code=400,
                detail="Cannot retry: episode has no command job",
            )

        status_data = await CommandService.get_command_status(str(command_id))
        if status_data.get("status") not in ("failed", "error"):
            raise HTTPException(
                status_code=400,
                detail=f"Episode is not in a failed state (current: {status_data.get('status')})",
            )

        episode_profile = _profile_name(detail.get("episode_profile"))
        speaker_profile = _profile_name(detail.get("speaker_profile"))
        content = detail.get("content")

        if not episode_profile or not speaker_profile:
            raise HTTPException(
                status_code=400,
                detail="Cannot retry: episode or speaker profile name missing from stored data",
            )
        if not content:
            raise HTTPException(
                status_code=400,
                detail="Cannot retry: episode content missing from stored data",
            )

        job_id = await CommandService.submit_command_job(
            "my_notebook",
            "generate_podcast",
            {
                "episode_profile": episode_profile,
                "speaker_profile": speaker_profile,
                "episode_name": detail.get("name") or "Retried Podcast Episode",
                "content": content,
                "briefing_suffix": None,
            },
        )

        return {"job_id": job_id, "message": "Retry submitted successfully"}
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error retrying podcast episode {id}: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)

@router.delete("/episodes/{id}")
async def delete_episode(id: str):
    try:
        episode = await Episode.get(id)
        audio_path = _safe_audio_path(episode.audio_file)
        if audio_path and audio_path.exists():
            audio_path.unlink()

        await episode.delete()
        return {"message": "Episode deleted successfully", "episode_id": id}
    except Exception as e:
        logger.error(f"Error deleting podcast episode {id}: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)

@router.get("/profiles")
async def get_profiles():
    try:
        return await get_podcast_profiles()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/episodes")
async def get_episodes():
    try:
        return {"episodes": await list_episodes()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/episodes")
async def create_episode(payload: CreateEpisodeRequest):
    try:
        episode = await create_podcast_episode(
            profile_id=payload.profile_id,
            briefing=payload.briefing,
            context_pack_id=payload.context_pack_id,
            notebook_id=payload.notebook_id,
        )
        return {
            "status": "success",
            "episode_id": episode.id,
            "name": episode.name,
            "briefing": episode.briefing
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/episodes/{id}")
async def get_episode(id: str):
    try:
        detail = await get_episode_detail(id)
        return detail
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/episodes/{id}/generate-audio")
async def generate_audio(id: str):
    try:
        result = await generate_episode_audio(id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/episodes/{id}/audio")
async def get_audio(id: str):
    try:
        # Check if episode exists
        await get_episode_detail(id)
        return get_episode_audio_file(id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
