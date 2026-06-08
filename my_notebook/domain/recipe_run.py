from dataclasses import dataclass, field


@dataclass(frozen=True)
class RecipeRun:
    run_id: str
    recipe_id: str
    input_ids: list[str] = field(default_factory=list)
    model_id: str = "local-chat-model"
    provider_mode: str = "local"
    prompt_version: str = "v1"
    output_note_id: str | None = None
