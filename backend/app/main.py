"""FastAPI application entry point."""

import asyncio
import contextlib
import os
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.api.asr import router as asr_router
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.dabba import router as dabba_router
from app.api.menu import router as menu_router
from app.api.orders import router as orders_router
from app.api.recommender import router as recommender_router
from app.api.sarvam import router as sarvam_router
from app.api.sessions import router as sessions_router
from app.api.swiggy_mcp import router as swiggy_mcp_router
from app.config import settings
from app.db.identity_repo import identity_repo

_KEEPALIVE_INTERVAL_SECONDS = 240  # 4 minutes to mitigate Neon scale-to-zero cold starts


async def _keepalive_loop() -> None:
    url = f"http://127.0.0.1:{settings.backend_port}/health"
    async with httpx.AsyncClient(timeout=5.0) as client:
        while True:
            await asyncio.sleep(_KEEPALIVE_INTERVAL_SECONDS)
            try:
                await client.get(url)
            except Exception:
                pass


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    task = None
    if not os.environ.get("PYTEST_CURRENT_TEST") and os.environ.get("DISABLE_KEEPALIVE") != "1":
        task = asyncio.create_task(_keepalive_loop())
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


app = FastAPI(
    title="MealMate AI",
    description="Voice-first food ordering demo — no real orders or payments.",
    version="0.2.0",
    lifespan=_lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _health_payload() -> dict:
    from app.agent.llm import _resolve_llm_provider

    return {"status": "ok", "llm_provider": _resolve_llm_provider()}


# Direct routes (used by Vite dev proxy and unit tests)
app.include_router(auth_router)
app.include_router(sessions_router)
app.include_router(chat_router)
app.include_router(orders_router)
app.include_router(sarvam_router)
app.include_router(swiggy_mcp_router)
app.include_router(dabba_router)
app.include_router(menu_router)
app.include_router(recommender_router)
app.include_router(asr_router)


@app.get("/health")
def health() -> dict:
    return _health_payload()


class ClaimIn(BaseModel):
    session_id: str
    phone: str
    display_name: str | None = None


@app.post("/identity/claim", include_in_schema=True)
def identity_claim(body: ClaimIn):
    try:
        return identity_repo.claim(body.session_id, body.phone, body.display_name)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/identity/me")
def identity_me(session_id: str):
    result = identity_repo.lookup(session_id)
    if not result:
        raise HTTPException(404, "Session is not linked to a user")
    return result


# /api-prefixed routes (used when FastAPI serves the built SPA in production Docker)
api_router = APIRouter(prefix="/api")
api_router.include_router(auth_router)
api_router.include_router(sessions_router)
api_router.include_router(chat_router)
api_router.include_router(orders_router)
api_router.include_router(sarvam_router)
api_router.include_router(swiggy_mcp_router)
api_router.include_router(dabba_router)
api_router.include_router(menu_router)
api_router.include_router(recommender_router)
api_router.include_router(asr_router)


@api_router.post("/identity/claim", include_in_schema=True)
def api_identity_claim(body: ClaimIn):
    return identity_claim(body)


@api_router.get("/identity/me")
def api_identity_me(session_id: str):
    return identity_me(session_id)


@api_router.get("/health")
def api_health() -> dict:
    return _health_payload()


app.include_router(api_router)


# Serve built frontend SPA if present (copied to backend/public in Dockerfile)
PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"
if PUBLIC_DIR.is_dir():
    _public_resolved = PUBLIC_DIR.resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")

        if full_path:
            candidate = (_public_resolved / full_path).resolve()
            if candidate.is_relative_to(_public_resolved) and candidate.is_file():
                return FileResponse(candidate)

        index_file = _public_resolved / "index.html"
        if not index_file.is_file():
            raise HTTPException(status_code=404, detail="Frontend build not found")
        return FileResponse(index_file)
