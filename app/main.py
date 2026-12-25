from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401  (register models with Base)
from app.config import get_settings
from app.db import Base, engine
from app.routers.v1 import auth, tasks
from app.mcp_server import create_mcp,security

@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Task Manager API", version="1.0.0", lifespan=lifespan)

mcp = create_mcp(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

v1 = APIRouter(prefix="/api/v1")


@v1.get("/health", tags=["meta"])
def health() -> dict[str, str]:
    return {"status": "ok"}


v1.include_router(auth.router)
v1.include_router(tasks.router)
app.include_router(v1)

app.mount("/tasks",mcp.streamable_http_app(transport_security=security))