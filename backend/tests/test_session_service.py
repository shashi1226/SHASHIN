from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from app.auth.security import hash_token
from app.services import session_service


@pytest.fixture
def fixed_now(monkeypatch):
    now = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(session_service, "utc_now", lambda: now)
    return now


@pytest.mark.asyncio
async def test_create_session_inserts_session_document(isolated_database, fixed_now):
    user_id = "user-123"
    token, csrf_token, expires_at = await session_service.create_session(user_id)

    sessions = isolated_database["sessions"]
    sessions.insert_one.assert_awaited_once()
    document = sessions.insert_one.await_args.args[0]

    assert token and csrf_token
    assert document["user_id"] == user_id
    assert document["created_at"] == fixed_now
    assert document["expires_at"] == expires_at
    assert document["revoked_at"] is None


@pytest.mark.asyncio
async def test_create_session_stores_only_token_hashes(isolated_database, fixed_now):
    token, csrf_token, _ = await session_service.create_session("user-456")
    document = isolated_database["sessions"].insert_one.await_args.args[0]

    assert document["token_hash"] == hash_token(token)
    assert document["csrf_token_hash"] == hash_token(csrf_token)
    assert token not in document.values()
    assert csrf_token not in document.values()


@pytest.mark.asyncio
async def test_create_session_expires_after_seven_days(isolated_database, fixed_now):
    _, _, expires_at = await session_service.create_session("user-789")

    assert session_service.SESSION_TTL_DAYS == 7
    assert expires_at == fixed_now + timedelta(days=7)


@pytest.mark.asyncio
async def test_find_active_session_uses_hashed_token_and_active_conditions(
    isolated_database, fixed_now
):
    token = "valid-session-token"
    expected = {"user_id": "user-123", "revoked_at": None}
    sessions = isolated_database["sessions"]
    sessions.find_one.return_value = expected

    result = await session_service.find_active_session(token)

    assert result is expected
    sessions.find_one.assert_awaited_once_with({
        "token_hash": hash_token(token),
        "revoked_at": None,
        "expires_at": {"$gt": fixed_now},
    })


@pytest.mark.asyncio
async def test_find_active_session_returns_none_for_invalid_token(
    isolated_database, fixed_now
):
    token = "invalid-session-token"
    sessions = isolated_database["sessions"]
    sessions.find_one.return_value = None

    assert await session_service.find_active_session(token) is None
    query = sessions.find_one.await_args.args[0]
    assert query["token_hash"] == hash_token(token)


@pytest.mark.asyncio
async def test_find_active_session_query_excludes_expired_sessions(
    isolated_database, fixed_now
):
    sessions = isolated_database["sessions"]
    sessions.find_one.return_value = None

    assert await session_service.find_active_session("expired-token") is None
    query = sessions.find_one.await_args.args[0]
    assert query["expires_at"] == {"$gt": fixed_now}


@pytest.mark.asyncio
async def test_find_active_session_query_excludes_revoked_sessions(
    isolated_database, fixed_now
):
    sessions = isolated_database["sessions"]
    sessions.find_one.return_value = None

    assert await session_service.find_active_session("revoked-token") is None
    query = sessions.find_one.await_args.args[0]
    assert query["revoked_at"] is None


@pytest.mark.asyncio
async def test_revoke_session_sets_revocation_timestamp(isolated_database, fixed_now):
    token = "session-to-revoke"
    sessions = isolated_database["sessions"]

    await session_service.revoke_session(token)

    sessions.update_one.assert_awaited_once_with(
        {"token_hash": hash_token(token), "revoked_at": None},
        {"$set": {"revoked_at": fixed_now}},
    )


@pytest.mark.asyncio
async def test_find_active_session_empty_token_skips_database(monkeypatch):
    database_access = Mock(side_effect=AssertionError("Unexpected database access"))
    monkeypatch.setattr(session_service, "get_database", database_access)

    assert await session_service.find_active_session("") is None
    database_access.assert_not_called()


@pytest.mark.asyncio
async def test_revoke_session_empty_token_skips_database(monkeypatch):
    database_access = Mock(side_effect=AssertionError("Unexpected database access"))
    monkeypatch.setattr(session_service, "get_database", database_access)

    assert await session_service.revoke_session("") is None
    database_access.assert_not_called()
