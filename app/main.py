
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .database import Base, engine
from . import models
from .auth import router as auth_router
from .commerce import router as commerce_router
from .mcp_server import mcp, mcp_asgi_app
from .seed import seed_database


Base.metadata.create_all(bind=engine)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load restaurant and dish data into the database
    seed_database()

    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API",
    description="Food ordering API with MCP and AI integration",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth_router)
app.include_router(commerce_router)


@app.get("/")
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health():
    return {"status": "healthy"}


app.mount("/mcp", mcp_asgi_app)
