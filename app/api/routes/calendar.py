from fastapi import APIRouter
from app.tools.tool_backend_adapter import get_calendar_summary

router = APIRouter(prefix="/calendar", tags=["calendar"])

@router.get("/summary/{person_name}")
def calendar_summary(person_name: str):
    return {"summary": get_calendar_summary(person_name)}
