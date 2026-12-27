
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .database import Base, engine
from . import models
from .auth import router as auth_router
from .commerce import router as commerce_router
from .mcp_server import mcp, mcp_asgi_app


Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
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
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "running",
    }


@app.get("/health")
def health():
    return {"status": "healthy"}

app.mount("/mcp", mcp_asgi_app)
