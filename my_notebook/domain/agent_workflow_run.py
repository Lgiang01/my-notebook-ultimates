from typing import ClassVar, List, Optional

from pydantic import Field

from my_notebook.domain.base import ObjectModel


class AgentWorkflowRun(ObjectModel):
    table_name: ClassVar[str] = "agent_workflow_run"
    objective: str
    context_pack_id: str
    context_ids: List[str] = Field(default_factory=list)
    model_id: str = "default-model"
    provider_mode: str = "local"
    status: str = "running"
    researcher_output: Optional[str] = None
    critic_output: Optional[str] = None
    output_note_id: Optional[str] = None
    citations: List[str] = Field(default_factory=list)
    citation_status: str = "PENDING"
    privacy_report_id: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    error_type: Optional[str] = None
