"""
Podcast domain models for managing episode profiles, speaker profiles, and episodes.
"""

from typing import ClassVar, List, Optional, Dict, Any
from pydantic import BaseModel
from my_notebook.domain.base import ObjectModel

class Speaker(BaseModel):
    name: str
    voice_id: Optional[str] = None
    backstory: Optional[str] = None
    personality: Optional[str] = None
    voice_model: Optional[str] = None  # string reference to model in DB (e.g. model:openai_tts)

class SpeakerProfile(ObjectModel):
    table_name: ClassVar[str] = "speaker_profile"
    name: str
    description: Optional[str] = None
    voice_model: Optional[str] = None
    speakers: List[Speaker] = []

class EpisodeProfile(ObjectModel):
    table_name: ClassVar[str] = "episode_profile"
    name: str
    description: Optional[str] = None
    speaker_config: str  # Name or reference to a SpeakerProfile
    outline_llm: Optional[str] = None  # string reference to model in DB
    transcript_llm: Optional[str] = None  # string reference to model in DB
    language: Optional[str] = None
    default_briefing: str
    num_segments: int = 5

class Episode(ObjectModel):
    table_name: ClassVar[str] = "episode"
    name: str
    briefing: Optional[str] = None
    episode_profile: Optional[Dict[str, Any]] = None
    speaker_profile: Optional[Dict[str, Any]] = None
    transcript: Optional[Dict[str, Any]] = None
    outline: Optional[Dict[str, Any]] = None
    command: Optional[str] = None  # Link to processing command if async
    content: Optional[str] = None  # Full merged transcript text
    audio_file: Optional[str] = None  # Path to generated audio file
