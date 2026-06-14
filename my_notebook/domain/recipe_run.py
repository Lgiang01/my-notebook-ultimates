from typing import ClassVar, List, Optional
from pydantic import Field
from my_notebook.domain.base import ObjectModel


class RecipeRun(ObjectModel):
    table_name: ClassVar[str] = "recipe_run"
    run_id: Optional[str] = None
    recipe_id: str
    input_ids: List[str] = Field(default_factory=list)
    model_id: str = "local-chat-model"
    provider_mode: str = "local"
    prompt_version: str = "v1"
    output_note_id: Optional[str] = None
