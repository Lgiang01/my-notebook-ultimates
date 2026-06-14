from typing import ClassVar, List, Optional
from pydantic import Field
from my_notebook.domain.base import ObjectModel


class PrivacyReport(ObjectModel):
    table_name: ClassVar[str] = "privacy_report"
    action_id: Optional[str] = None
    provider_mode: str
    destination: str
    context_items: List[str] = Field(default_factory=list)
    secret_scan_status: str = "PASS"
    citation_status: str = "PASS"
    export_allowed: bool = True
    warnings: List[str] = Field(default_factory=list)
