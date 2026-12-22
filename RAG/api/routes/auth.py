from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from core.auth import (
    authenticate_user,
    create_session,
    create_user,
    extract_token,
    get_user_by_token,
    revoke_session,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


class SignupPayload(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=4, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)


class LoginPayload(BaseModel):
    email: str = Field(..., min_length=4, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key="aura_session",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=30 * 24 * 60 * 60,
        path="/",
    )


@router.get("/me")
def me(request: Request) -> dict:
    user = get_user_by_token(extract_token(request))
    if not user:
        return {"authenticated": False, "user": None}
    return {"authenticated": True, "user": user}


@router.post("/signup", status_code=201)
def signup(payload: SignupPayload, response: Response) -> dict:
    try:
        user = create_user(name=payload.name, email=payload.email, password=payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    token = create_session(user["id"])
    _set_cookie(response, token)
    return {"authenticated": True, "user": user, "token": token}


@router.post("/login")
def login(payload: LoginPayload, response: Response) -> dict:
    user = authenticate_user(email=payload.email, password=payload.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_session(user["id"])
    _set_cookie(response, token)
    return {"authenticated": True, "user": user, "token": token}


@router.post("/logout")
def logout(request: Request, response: Response) -> dict:
    revoke_session(extract_token(request))
    response.delete_cookie(key="aura_session", path="/")
    return {"authenticated": False, "user": None}
