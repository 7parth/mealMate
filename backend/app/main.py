"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.chat import router as chat_router
from app.api.orders import router as orders_router
from app.api.sarvam import router as sarvam_router
from app.api.sessions import router as sessions_router
from app.api.swiggy_mcp import router as swiggy_mcp_router
from app.config import settings

app = FastAPI(
    title="MealMate AI",
    description="Voice-first food ordering demo — no real orders or payments.",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sessions_router)
app.include_router(chat_router)
app.include_router(orders_router)
app.include_router(sarvam_router)
app.include_router(swiggy_mcp_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "llm_provider": settings.llm_provider}
