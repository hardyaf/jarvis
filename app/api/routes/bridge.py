from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.tools.calendar.service import add_calendar_event, get_calendar_summary, get_calendar_view
from app.tools.lists.service import (
    add_list_item,
    clear_list_items,
    delete_list,
    get_list_items,
    mark_list_item_complete,
    mark_list_item_open,
    remove_list_item,
)

router = APIRouter(prefix="/bridge", tags=["bridge"])


class BridgeInvokeRequest(BaseModel):
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)


@router.post("/invoke")
def invoke_bridge_tool(payload: BridgeInvokeRequest):
    tool = (payload.tool or "").strip()
    args = payload.args or {}

    try:
        result = _invoke_tool(tool, args)
    except HTTPException:
        raise
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    return {"ok": True, "result": result}


def _invoke_tool(tool: str, args: dict[str, Any]):
    if tool == "lists.add_list_item":
        return add_list_item(
            list_name=str(args.get("list_name", "")),
            item_text=str(args.get("item_text", "")),
            quantity=args.get("quantity"),
        )
    if tool == "lists.get_list_items":
        return get_list_items(list_name=str(args.get("list_name", "")))
    if tool == "lists.remove_list_item":
        return remove_list_item(
            list_name=str(args.get("list_name", "")),
            item_text=str(args.get("item_text", "")),
        )
    if tool == "lists.mark_list_item_complete":
        return mark_list_item_complete(
            list_name=str(args.get("list_name", "")),
            item_text=str(args.get("item_text", "")),
        )
    if tool == "lists.mark_list_item_open":
        return mark_list_item_open(
            list_name=str(args.get("list_name", "")),
            item_text=str(args.get("item_text", "")),
        )
    if tool == "lists.clear_list_items":
        status = args.get("status")
        return clear_list_items(
            list_name=str(args.get("list_name", "")),
            status=str(status) if status is not None else None,
        )
    if tool == "lists.delete_list":
        return delete_list(list_name=str(args.get("list_name", "")))

    if tool == "calendar.get_calendar_summary":
        return {"summary": get_calendar_summary(person_name=args.get("person_name"))}
    if tool == "calendar.get_calendar_view":
        return get_calendar_view(
            person_name=args.get("person_name"),
            window=str(args.get("window", "daily")),
        )
    if tool == "calendar.add_calendar_event":
        invitees = args.get("invitees", [])
        if not isinstance(invitees, list):
            invitees = []
        return add_calendar_event(
            title=str(args.get("title", "")),
            subject=str(args.get("subject", "")),
            invitees=[str(x) for x in invitees],
            start_at=str(args.get("start_at", "")),
            end_at=(str(args.get("end_at")) if args.get("end_at") is not None else None),
            person_name=(str(args.get("person_name")) if args.get("person_name") is not None else None),
        )

    raise HTTPException(status_code=404, detail=f"Tool not supported by bridge: {tool}")
