from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from api.routes import router

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"

app = FastAPI(title="Catan API")
app.include_router(router)

app.mount("/", StaticFiles(directory= WEB_DIR, html = True), name = "web")
