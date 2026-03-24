from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from app.api.routes.health import router as health_router
from app.api.routes.ask import router as ask_router
from app.api.routes.lists import router as lists_router
from app.api.routes.calendar import router as calendar_router
from app.api.routes.recipes import router as recipes_router
from app.api.routes.devices import router as devices_router
from app.api.routes.voice import router as voice_router
from app.api.routes.bridge import router as bridge_router


app = FastAPI(title="Jarvis", version="0.1.0")

app.include_router(health_router)
app.include_router(ask_router)
app.include_router(lists_router)
app.include_router(calendar_router)
app.include_router(recipes_router)
app.include_router(devices_router)
app.include_router(voice_router)
app.include_router(bridge_router)


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/voice", status_code=307)
