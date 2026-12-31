from datetime import datetime, timezone

from app.config import get_cookie_secure, get_cookie_samesite

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pymongo.errors import DuplicateKeyError

from app.auth.dependencies import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    get_current_user,
    require_allowed_origin,
    require_csrf,
)
from app.auth.schemas import LoginRequest, RegisterRequest
from app.auth.security import derive_csrf_token, hash_token, hash_password, password_hash_needs_rehash, verify_password
from app.database.connection import get_database
from app.services.session_service import create_session, revoke_session, rotate_session_csrf

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _cookie_settings() -> dict:
    secure = get_cookie_secure()
    return {
        "httponly": True,
        "secure": secure,
        "samesite": get_cookie_samesite(),
        "path": "/",
    }


def _set_session_cookies(response: Response, token: str, csrf_token: str, expires_at) -> None:
    settings = _cookie_settings()
    max_age = max(0, int((expires_at - datetime.now(timezone.utc)).total_seconds()))
    response.set_cookie(
        SESSION_COOKIE_NAME,
        token,
        max_age=max_age,
        expires=expires_at,
        **settings,
    )
    response.set_cookie(
        CSRF_COOKIE_NAME,
        csrf_token,
        max_age=max_age,
        expires=expires_at,
        httponly=False,
        **{key: value for key, value in settings.items() if key != "httponly"},
    )


def _clear_session_cookies(response: Response) -> None:
    settings = _cookie_settings()
    response.delete_cookie(SESSION_COOKIE_NAME, path="/", secure=settings["secure"], httponly=True, samesite=settings["samesite"])
    response.delete_cookie(CSRF_COOKIE_NAME, path="/", secure=settings["secure"], httponly=False, samesite=settings["samesite"])


def _public_user(user: dict) -> dict:
    return {
        "id": str(user["_id"]),
        "display_name": user["display_name"],
        "email": user["email"],
        "created_at": user["created_at"].isoformat(),
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, request: Request, response: Response):
    require_allowed_origin(request)
    users = get_database()["users"]
    email = str(payload.email).strip().lower()
    now = datetime.now(timezone.utc)
    user = {
        "display_name": payload.display_name.strip(),
        "email": email,
        "password_hash": hash_password(payload.password),
        "created_at": now,
        "updated_at": now,
        "is_active": True,
    }
    try:
        result = await users.insert_one(user)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user["_id"] = result.inserted_id
    token, csrf_token, expires_at = await create_session(result.inserted_id)
    _set_session_cookies(response, token, csrf_token, expires_at)
    return {"status": "success", "user": _public_user(user), "csrf_token": csrf_token}


@router.post("/login")
async def login(payload: LoginRequest, request: Request, response: Response):
    require_allowed_origin(request)
    users = get_database()["users"]
    email = str(payload.email).strip().lower()
    user = await users.find_one({"email": email, "is_active": True})
    if user is None or not verify_password(user.get("password_hash", ""), payload.password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    if password_hash_needs_rehash(user["password_hash"]):
        await users.update_one(
            {"_id": user["_id"]},
            {"$set": {"password_hash": hash_password(payload.password), "updated_at": datetime.now(timezone.utc)}},
        )

    token, csrf_token, expires_at = await create_session(user["_id"])
    _set_session_cookies(response, token, csrf_token, expires_at)
    return {"status": "success", "user": _public_user(user), "csrf_token": csrf_token}


@router.get("/me")
async def current_user(
    request: Request,
    response: Response,
    user: dict = Depends(get_current_user),
):
    # A fresh token is returned to the frontend because the Vercel origin
    # cannot read a JavaScript cookie scoped to the separate Render domain.
    session_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    csrf_token = derive_csrf_token(session_token)
    session = request.state.auth_session
    if session.get("csrf_token_hash") != hash_token(csrf_token):
        await rotate_session_csrf(session["_id"], csrf_token)
    expires_at = session["expires_at"]
    max_age = max(0, int((expires_at - datetime.now(timezone.utc)).total_seconds()))
    settings = _cookie_settings()
    response.set_cookie(
        CSRF_COOKIE_NAME,
        csrf_token,
        max_age=max_age,
        expires=expires_at,
        httponly=False,
        secure=settings["secure"],
        samesite=settings["samesite"],
        path="/",
    )
    return {"status": "success", "user": _public_user(user), "csrf_token": csrf_token}


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    user: dict = Depends(get_current_user),
):
    require_csrf(request)
    token = request.cookies.get(SESSION_COOKIE_NAME, "")
    await revoke_session(token)
    _clear_session_cookies(response)
    return {"status": "success", "message": "Logged out successfully."}
