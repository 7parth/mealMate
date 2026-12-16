"""Authentication endpoints: Phone OTP request/verify, signed bearer/cookie session, preferences."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response
from pydantic import BaseModel

from app.db.auth_repo import auth_repo, verify_token

router = APIRouter(prefix="/auth", tags=["auth"])

AUTH_COOKIE_NAME = "mealmate_token"


class OtpRequestIn(BaseModel):
    phone: str


class OtpVerifyIn(BaseModel):
    challenge_id: str
    phone: str
    code: str
    session_id: str
    display_name: Optional[str] = None


class PreferencesPatchIn(BaseModel):
    preferences: dict[str, Any]


def get_optional_user(
    authorization: Optional[str] = Header(default=None),
    mealmate_token: Optional[str] = Cookie(default=None),
) -> Optional[dict[str, Any]]:
    token: Optional[str] = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif mealmate_token:
        token = mealmate_token.strip()
    if not token:
        return None
    try:
        return verify_token(token)
    except ValueError:
        return None


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    mealmate_token: Optional[str] = Cookie(default=None),
) -> dict[str, Any]:
    token: Optional[str] = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif mealmate_token:
        token = mealmate_token.strip()

    if not token:
        raise HTTPException(status_code=401, detail="Authentication required.")
    try:
        return verify_token(token)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@router.post("/otp/request")
def request_otp(body: OtpRequestIn) -> dict[str, Any]:
    try:
        return auth_repo.request_otp(body.phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/otp/verify")
def verify_otp(body: OtpVerifyIn, response: Response) -> dict[str, Any]:
    try:
        res = auth_repo.verify_otp(
            challenge_id=body.challenge_id,
            phone=body.phone,
            code=body.code,
            session_id=body.session_id,
            display_name=body.display_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=res["access_token"],
        httponly=True,
        samesite="lax",
        max_age=7 * 24 * 3600,
    )
    return res


@router.get("/me")
def get_me(claims: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    profile = auth_repo.get_user_profile(claims["sub"])
    if not profile:
        raise HTTPException(status_code=404, detail="User not found")
    return profile


@router.patch("/preferences")
def patch_preferences(
    body: PreferencesPatchIn,
    claims: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    try:
        prefs = auth_repo.update_preferences(claims["sub"], body.preferences)
        return {"user_id": claims["sub"], "preferences": prefs}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/logout")
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(key=AUTH_COOKIE_NAME, samesite="lax")
    return {"logged_out": True}
