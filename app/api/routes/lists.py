from fastapi import APIRouter
from app.schemas.api import AddListItemRequest
from app.tools.tool_backend_adapter import add_list_item, get_list_items

router = APIRouter(prefix="/lists", tags=["lists"])

@router.post("/add-item")
def add_item(payload: AddListItemRequest):
    return add_list_item(payload.list_name, payload.item_text, payload.quantity)

@router.get("/{list_name}")
def get_list(list_name: str):
    return get_list_items(list_name)
