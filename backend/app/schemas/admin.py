from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict


class AdminAuditEntry(BaseModel):
    audit_id: int
    actor_user_id: UUID
    target_type: str
    target_id: str
    action: str
    changed_fields: list[str]
    details: dict
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
