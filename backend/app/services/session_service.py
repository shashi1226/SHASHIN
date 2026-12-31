from datetime import timedelta

from app.auth.security import derive_csrf_token, generate_session_token, hash_token, utc_now
from app.database.connection import get_database

SESSION_TTL_DAYS = 7


def auth_collections():
    database = get_database()
    return database["users"], database["sessions"]


async def ensure_auth_indexes() -> None:
    """Create indexes required by authentication; safe to run at startup."""
    users, sessions = auth_collections()
    await users.create_index("email", unique=True, name="uq_users_email")
    await sessions.create_index("token_hash", unique=True, name="uq_sessions_token_hash")
    await sessions.create_index("user_id", name="ix_sessions_user_id")
    await sessions.create_index(
        "expires_at", expireAfterSeconds=0, name="ttl_sessions_expires_at"
    )


async def create_session(user_id) -> tuple[str, str, object]:
    """Create a server-side session; only token hashes are stored."""
    _, sessions = auth_collections()
    token = generate_session_token()
    csrf_token = derive_csrf_token(token)
    now = utc_now()
    expires_at = now + timedelta(days=SESSION_TTL_DAYS)
    await sessions.insert_one(
        {
            "user_id": user_id,
            "token_hash": hash_token(token),
            "csrf_token_hash": hash_token(csrf_token),
            "created_at": now,
            "expires_at": expires_at,
            "revoked_at": None,
        }
    )
    return token, csrf_token, expires_at


async def find_active_session(token: str):
    if not token:
        return None
    _, sessions = auth_collections()
    now = utc_now()
    return await sessions.find_one(
        {
            "token_hash": hash_token(token),
            "revoked_at": None,
            "expires_at": {"$gt": now},
        }
    )


async def revoke_session(token: str) -> None:
    if not token:
        return
    _, sessions = auth_collections()
    await sessions.update_one(
        {"token_hash": hash_token(token), "revoked_at": None},
        {"$set": {"revoked_at": utc_now()}},
    )


async def rotate_session_csrf(session_id, csrf_token: str) -> None:
    """Replace the CSRF token hash for an active session."""
    _, sessions = auth_collections()
    await sessions.update_one(
        {"_id": session_id, "revoked_at": None, "expires_at": {"$gt": utc_now()}},
        {"$set": {"csrf_token_hash": hash_token(csrf_token)}},
    )
