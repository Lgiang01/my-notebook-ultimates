from dataclasses import dataclass, field


@dataclass(frozen=True)
class ContextPack:
    context_pack_id: str
    name: str
    selected_sources: list[str] = field(default_factory=list)
    selected_notes: list[str] = field(default_factory=list)
    max_tokens: int = 12000
    provider_allowed_modes: tuple[str, ...] = ("local", "private-lan")
