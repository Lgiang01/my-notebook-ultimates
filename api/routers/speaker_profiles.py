from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from loguru import logger
from pydantic import BaseModel, Field

from my_notebook.database.repository import repo_query
from my_notebook.domain.podcast import SpeakerProfile

router = APIRouter()

SAFE_ERROR_DETAIL = "The requested operation could not be completed."


class SpeakerProfileResponse(BaseModel):
    id: str
    name: str
    description: str
    voice_model: Optional[str] = None
    speakers: List[Dict[str, Any]]
    tts_provider: Optional[str] = None
    tts_model: Optional[str] = None


class SpeakerProfileCreate(BaseModel):
    name: str = Field(..., description="Unique profile name")
    description: str = Field("", description="Profile description")
    voice_model: Optional[str] = Field(None, description="Model record ID for TTS")
    speakers: List[Dict[str, Any]] = Field(
        ..., description="Array of speaker configurations"
    )
    tts_provider: Optional[str] = None
    tts_model: Optional[str] = None


async def _get_speaker_profile_by_name(profile_name: str) -> Optional[SpeakerProfile]:
    result = await repo_query(
        "SELECT * FROM speaker_profile WHERE name = $name LIMIT 1",
        {"name": profile_name},
    )
    return SpeakerProfile(**result[0]) if result else None


def _speakers_to_dicts(profile: SpeakerProfile) -> List[Dict[str, Any]]:
    return [
        speaker.model_dump() if hasattr(speaker, "model_dump") else dict(speaker)
        for speaker in profile.speakers
    ]


def _optional_str(value: Any) -> Optional[str]:
    return value if isinstance(value, str) else None


def _profile_to_response(profile: SpeakerProfile) -> SpeakerProfileResponse:
    return SpeakerProfileResponse(
        id=str(profile.id),
        name=profile.name,
        description=profile.description or "",
        voice_model=profile.voice_model,
        speakers=_speakers_to_dicts(profile),
        tts_provider=_optional_str(getattr(profile, "tts_provider", None)),
        tts_model=_optional_str(getattr(profile, "tts_model", None)),
    )


@router.get("/speaker-profiles", response_model=List[SpeakerProfileResponse])
async def list_speaker_profiles():
    """List all available speaker profiles."""
    try:
        profiles = await SpeakerProfile.get_all(order_by="name asc")
        return [_profile_to_response(profile) for profile in profiles]
    except Exception as e:
        logger.error(f"Failed to fetch speaker profiles: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.get("/speaker-profiles/{profile_name}", response_model=SpeakerProfileResponse)
async def get_speaker_profile(profile_name: str):
    """Get a specific speaker profile by name."""
    try:
        profile = await _get_speaker_profile_by_name(profile_name)
        if not profile:
            raise HTTPException(
                status_code=404, detail=f"Speaker profile '{profile_name}' not found"
            )

        return _profile_to_response(profile)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch speaker profile '{profile_name}': {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.post("/speaker-profiles", response_model=SpeakerProfileResponse)
async def create_speaker_profile(profile_data: SpeakerProfileCreate):
    """Create a new speaker profile."""
    try:
        profile = SpeakerProfile(
            name=profile_data.name,
            description=profile_data.description,
            voice_model=profile_data.voice_model,
            speakers=profile_data.speakers,
        )

        await profile.save()
        return _profile_to_response(profile)
    except Exception as e:
        logger.error(f"Failed to create speaker profile: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.put("/speaker-profiles/{profile_id}", response_model=SpeakerProfileResponse)
async def update_speaker_profile(profile_id: str, profile_data: SpeakerProfileCreate):
    """Update an existing speaker profile."""
    try:
        profile = await SpeakerProfile.get(profile_id)
        if not profile:
            raise HTTPException(
                status_code=404, detail=f"Speaker profile '{profile_id}' not found"
            )

        profile.name = profile_data.name
        profile.description = profile_data.description
        profile.voice_model = profile_data.voice_model
        profile.speakers = profile_data.speakers

        await profile.save()
        return _profile_to_response(profile)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update speaker profile: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.delete("/speaker-profiles/{profile_id}")
async def delete_speaker_profile(profile_id: str):
    """Delete a speaker profile."""
    try:
        profile = await SpeakerProfile.get(profile_id)
        if not profile:
            raise HTTPException(
                status_code=404, detail=f"Speaker profile '{profile_id}' not found"
            )

        await profile.delete()
        return {"message": "Speaker profile deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete speaker profile: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.post(
    "/speaker-profiles/{profile_id}/duplicate", response_model=SpeakerProfileResponse
)
async def duplicate_speaker_profile(profile_id: str):
    """Duplicate a speaker profile."""
    try:
        original = await SpeakerProfile.get(profile_id)
        if not original:
            raise HTTPException(
                status_code=404, detail=f"Speaker profile '{profile_id}' not found"
            )

        duplicate = SpeakerProfile(
            name=f"{original.name} - Copy",
            description=original.description,
            voice_model=original.voice_model,
            speakers=_speakers_to_dicts(original),
        )

        await duplicate.save()
        return _profile_to_response(duplicate)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to duplicate speaker profile: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)
