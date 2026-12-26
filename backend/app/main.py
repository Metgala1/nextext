import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.attachments import router as attachments_router
from app.api.auth import router as auth_router
from app.api.blocks import router as blocks_router
from app.api.broadcast_lists import router as broadcast_lists_router
from app.api.calls import router as calls_router
from app.api.contacts import router as contacts_router
from app.api.conversations import router as conversations_router
from app.api.health import router as health_router
from app.api.messages import (
    router as messages_router,
)
from app.api.messages import (
    starred_router as starred_messages_router,
)
from app.api.statuses import router as statuses_router
from app.api.users import router as users_router
from app.core.config import settings
from app.db.database import engine
from app.services.call_expiry_worker import run_call_expiry_worker
from app.websockets.router import router as websocket_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    expiry_task = asyncio.create_task(
        run_call_expiry_worker()
    )

    try:
        yield
    finally:
        expiry_task.cancel()

        with suppress(asyncio.CancelledError):
            await expiry_task

        await engine.dispose()

app = FastAPI(
    title=settings.APP_NAME,
    description="Backend API for the NexText messaging application",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



@app.get("/")
async def root():
    return {
        "message": "Welcome to the NexText API",
        "environment": settings.ENVIRONMENT
        }

app.include_router(health_router)

app.include_router(
    auth_router,
    prefix="/api/v1",
)
app.include_router(
    users_router,
    prefix="/api/v1",
)

app.include_router(
    contacts_router,
    prefix="/api/v1",
)

app.include_router(
    conversations_router,
    prefix="/api/v1",
)

app.include_router(
    messages_router,
    prefix="/api/v1",
)

app.include_router(
    starred_messages_router,
    prefix="/api/v1",
)

app.include_router(
    websocket_router,
    prefix="/api/v1",
)

app.include_router(
    blocks_router,
    prefix="/api/v1",
)

app.include_router(
    broadcast_lists_router,
    prefix="/api/v1",
)

app.include_router(
    attachments_router,
    prefix="/api/v1",
)

app.include_router(
    calls_router,
    prefix="/api/v1",
)

app.include_router(
    statuses_router,
    prefix="/api/v1",
)