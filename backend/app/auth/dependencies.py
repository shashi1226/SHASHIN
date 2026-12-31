import secrets
from app.config import allowed_origins
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request, status

from app.auth.security import hash_token
from app.database.connection import get_database
from app.services.session_service import find_active_session

SESSION_COOKIE_NAME = "shashin_session"
CSRF_COOKIE_NAME = "shashin_csrf"




def require_allowed_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin or origin not in allowed_origins():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not allowed.",
        )


async def get_current_user(request: Request) -> dict:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    session = await find_active_session(token or "")
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    users = get_database()["users"]
    user = await users.find_one({"_id": session["user_id"], "is_active": True})
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    request.state.auth_session = session
    return user


def require_csrf(request: Request) -> None:
    require_allowed_origin(request)
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME, "")
    header_token = request.headers.get("x-csrf-token", "")
    session = getattr(request.state, "auth_session", None)
    if not cookie_token or not header_token or not secrets.compare_digest(cookie_token, header_token):
        raise HTTPException(status_code=403, detail="CSRF validation failed.")
    if session is None or not secrets.compare_digest(
        hash_token(header_token), session.get("csrf_token_hash", "")
    ):
        raise HTTPException(status_code=403, detail="CSRF validation failed.")


async def require_authenticated_csrf(
    request: Request,
    user: dict = Depends(get_current_user),
) -> dict:
    """Require a valid session plus Origin and double-submit CSRF validation."""
    require_csrf(request)
    return user
