from pydantic import BaseModel, Field
from typing import Any

class AskRequest(BaseModel):
    text: str
    task_type: str = Field(default="retrieval")
    person_name: str | None = None
    context: dict[str, Any] | None = None

class AddListItemRequest(BaseModel):
    list_name: str
    item_text: str
    quantity: str | None = None

class DeviceActionRequest(BaseModel):
    device_name: str
    action_name: str
    action_payload: dict[str, Any] | None = None
