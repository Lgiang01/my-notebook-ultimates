from dataclasses import dataclass, field


@dataclass(frozen=True)
class PrivacyReport:
    action_id: str
    provider_mode: str
    destination: str
    context_items: list[str] = field(default_factory=list)
    secret_scan_status: str = "PASS"
    citation_status: str = "PASS"
    export_allowed: bool = True
    warnings: list[str] = field(default_factory=list)
