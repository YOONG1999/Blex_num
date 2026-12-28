from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from .config import settings
from .database import Base, engine
from .routes import router

Base.metadata.create_all(bind=engine)
app = FastAPI(title=settings.app_name, docs_url=None, redoc_url=None)
app.include_router(router)

frontend_path = Path(settings.frontend_dir).resolve()
if frontend_path.exists():
    app.mount("/assets", StaticFiles(directory=str(frontend_path)), name="assets")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/")
def home():
    index = frontend_path / "index.html"
    if index.exists():
        return FileResponse(index)
    return {"service": settings.app_name}
