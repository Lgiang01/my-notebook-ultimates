from typing import ClassVar, List, Optional
from pydantic import Field
from my_notebook.domain.base import ObjectModel


class ContextPack(ObjectModel):
    table_name: ClassVar[str] = "context_pack"
    name: str
    selected_sources: List[str] = Field(default_factory=list)
    selected_notes: List[str] = Field(default_factory=list)
    max_tokens: int = 64000
    provider_allowed_modes: List[str] = Field(default_factory=lambda: ["local", "private-lan"])
