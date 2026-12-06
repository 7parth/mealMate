"""FastAPI routes for Campus Dabba demo subscription mode (no MCP calls)."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.db import dabba_repo

router = APIRouter(prefix="/dabba", tags=["dabba"])


class SubscribeRequest(BaseModel):
    session_id: str
    plan_id: str
    drop_point_id: str


class PauseRequest(BaseModel):
    session_id: str


class TopupRequest(BaseModel):
    session_id: str
    amount_paise: int


class VoteRequest(BaseModel):
    session_id: str
    plan_id: str
    week_start: Optional[str] = None
    item_key: str


class SelectDropPointRequest(BaseModel):
    session_id: str
    drop_point_id: str


class CreateSquadRequest(BaseModel):
    session_id: str
    drop_point_id: str


class JoinSquadRequest(BaseModel):
    session_id: str
    invite_code: str


@router.get("/availability")
def dabba_availability() -> dict[str, bool]:
    return {"demo": True, "live_mcp": False}


@router.get("/plans")
def get_dabba_plans(campus_zone: Optional[str] = Query(default=None)) -> dict[str, Any]:
    return {"plans": dabba_repo.list_plans(campus_zone=campus_zone)}


@router.post("/subscribe")
def subscribe_dabba(body: SubscribeRequest) -> dict[str, Any]:
    try:
        return dabba_repo.create_subscription(body.session_id, body.plan_id, body.drop_point_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/subscription")
def get_dabba_subscription(session_id: str = Query(...)) -> dict[str, Any]:
    return {"subscription": dabba_repo.get_subscription(session_id)}


@router.post("/subscription/pause")
def pause_dabba_subscription(body: PauseRequest) -> dict[str, Any]:
    sub = dabba_repo.pause_subscription(body.session_id)
    if not sub:
        raise HTTPException(status_code=404, detail="No active subscription found")
    return sub


@router.get("/credits")
def get_dabba_credits(session_id: str = Query(...)) -> dict[str, Any]:
    return dabba_repo.get_credits(session_id)


@router.post("/credits/topup")
def topup_dabba_credits(body: TopupRequest) -> dict[str, Any]:
    try:
        return dabba_repo.topup_credits(body.session_id, body.amount_paise)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/menu")
def get_dabba_menu(
    plan_id: str = Query(...),
    week_start: Optional[str] = Query(default=None),
) -> dict[str, Any]:
    try:
        return dabba_repo.get_menu(plan_id=plan_id, week_start=week_start)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/vote")
def vote_dabba_menu(body: VoteRequest) -> dict[str, Any]:
    return dabba_repo.cast_vote(body.session_id, body.plan_id, body.week_start, body.item_key)


@router.get("/drop-points")
def get_dabba_drop_points(campus_zone: Optional[str] = Query(default=None)) -> dict[str, Any]:
    return {"drop_points": dabba_repo.list_drop_points(campus_zone=campus_zone)}


@router.post("/drop-point/select")
def select_dabba_drop_point(body: SelectDropPointRequest) -> dict[str, Any]:
    try:
        return dabba_repo.select_drop_point(body.session_id, body.drop_point_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/squad/create")
def create_dabba_squad(body: CreateSquadRequest) -> dict[str, Any]:
    return dabba_repo.create_squad(body.session_id, body.drop_point_id)


@router.post("/squad/join")
def join_dabba_squad(body: JoinSquadRequest) -> dict[str, Any]:
    try:
        return dabba_repo.join_squad(body.session_id, body.invite_code)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/squad")
def get_dabba_squad(session_id: str = Query(...)) -> dict[str, Any]:
    return {"squad": dabba_repo.get_squad(session_id)}
