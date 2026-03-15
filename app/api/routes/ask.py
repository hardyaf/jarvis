from fastapi import APIRouter, Depends

from app.dependencies import get_model_provider
from app.schemas.api import AskRequest
from app.core.router import route_request

router = APIRouter(tags=["ask"])

@router.post("/ask")
def ask(payload: AskRequest, provider = Depends(get_model_provider)):
    return route_request(payload, provider)
