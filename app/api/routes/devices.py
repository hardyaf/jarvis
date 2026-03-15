from fastapi import APIRouter
from app.schemas.api import DeviceActionRequest
from app.tools.devices.service import perform_device_action

router = APIRouter(prefix="/devices", tags=["devices"])

@router.post("/action")
def device_action(payload: DeviceActionRequest):
    return perform_device_action(payload.device_name, payload.action_name, payload.action_payload)
