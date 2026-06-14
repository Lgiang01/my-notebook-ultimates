from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from api.podcast_service import (
    get_podcast_profiles,
    create_podcast_episode,
    list_episodes,
    get_episode_detail,
    generate_episode_audio,
    get_episode_audio_file
)

router = APIRouter()

class CreateEpisodeRequest(BaseModel):
    profile_id: str
    briefing: Optional[str] = None
    context_pack_id: Optional[str] = None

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
            context_pack_id=payload.context_pack_id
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
