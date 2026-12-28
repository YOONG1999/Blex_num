import asyncio
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from .config import settings
from .database import Base, engine
from .routes import router
from .cleanup import cleanup_expired_numbers

Base.metadata.create_all(bind=engine)
app = FastAPI(title=settings.app_name, docs_url=None, redoc_url=None)
app.include_router(router)
cleanup_task = None

frontend_path = Path(settings.frontend_dir).resolve()
if frontend_path.exists():
    app.mount("/assets", StaticFiles(directory=str(frontend_path)), name="assets")

@app.on_event("startup")
async def start_cleanup():
    global cleanup_task
    cleanup_task = asyncio.create_task(cleanup_expired_numbers())

@app.on_event("shutdown")
async def stop_cleanup():
    if cleanup_task:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/")
def home():
    index = frontend_path / "index.html"
    if index.exists():
        return FileResponse(index)
    return {"service": settings.app_name}
