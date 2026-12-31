from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.auth import dependencies


def make_request(cookies=None):
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/api/v1/auth/me",
        "raw_path": b"/api/v1/auth/me",
        "query_string": b"",
        "headers": [],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
        "root_path": "",
    }
    request = Request(scope)
    request._cookies = cookies or {}
    return request


@pytest.mark.asyncio
async def test_valid_session_authenticates_user(monkeypatch):
    session = {"user_id": "user-123", "token_hash": "hashed-token"}
    user = {"_id": "user-123", "display_name": "Test User", "is_active": True}
    find_session = AsyncMock(return_value=session)
    users = MagicMock()
    users.find_one = AsyncMock(return_value=user)
    database = MagicMock()
    database.__getitem__.return_value = users
    monkeypatch.setattr(dependencies, "find_active_session", find_session)
    monkeypatch.setattr(dependencies, "get_database", lambda: database)

    request = make_request({"shashin_session": "valid-token"})
    result = await dependencies.get_current_user(request)

    assert result is user
    find_session.assert_awaited_once_with("valid-token")
    users.find_one.assert_awaited_once_with({"_id": "user-123", "is_active": True})


@pytest.mark.asyncio
async def test_missing_session_cookie_returns_401(monkeypatch):
    find_session = AsyncMock(return_value=None)
    monkeypatch.setattr(dependencies, "find_active_session", find_session)

    with pytest.raises(HTTPException) as exc:
        await dependencies.get_current_user(make_request())

    assert exc.value.status_code == 401
    find_session.assert_awaited_once_with("")


@pytest.mark.asyncio
async def test_invalid_session_returns_401(monkeypatch):
    find_session = AsyncMock(return_value=None)
    monkeypatch.setattr(dependencies, "find_active_session", find_session)

    with pytest.raises(HTTPException) as exc:
        await dependencies.get_current_user(make_request({"shashin_session": "invalid-token"}))

    assert exc.value.status_code == 401
    find_session.assert_awaited_once_with("invalid-token")


@pytest.mark.asyncio
async def test_expired_session_returns_401(monkeypatch):
    # The session service returns None when the database expiry filter rejects it.
    find_session = AsyncMock(return_value=None)
    monkeypatch.setattr(dependencies, "find_active_session", find_session)

    with pytest.raises(HTTPException) as exc:
        await dependencies.get_current_user(make_request({"shashin_session": "expired-token"}))

    assert exc.value.status_code == 401
    find_session.assert_awaited_once_with("expired-token")


@pytest.mark.asyncio
async def test_revoked_session_returns_401(monkeypatch):
    # The session service returns None when revoked_at is not None.
    find_session = AsyncMock(return_value=None)
    monkeypatch.setattr(dependencies, "find_active_session", find_session)

    with pytest.raises(HTTPException) as exc:
        await dependencies.get_current_user(make_request({"shashin_session": "revoked-token"}))

    assert exc.value.status_code == 401
    find_session.assert_awaited_once_with("revoked-token")


@pytest.mark.asyncio
async def test_inactive_user_returns_401(monkeypatch):
    session = {"user_id": "user-inactive"}
    find_session = AsyncMock(return_value=session)
    users = MagicMock()
    users.find_one = AsyncMock(return_value=None)
    database = MagicMock()
    database.__getitem__.return_value = users
    monkeypatch.setattr(dependencies, "find_active_session", find_session)
    monkeypatch.setattr(dependencies, "get_database", lambda: database)

    with pytest.raises(HTTPException) as exc:
        await dependencies.get_current_user(
            make_request({"shashin_session": "inactive-user-session"})
        )

    assert exc.value.status_code == 401
    users.find_one.assert_awaited_once_with({"_id": "user-inactive", "is_active": True})


@pytest.mark.asyncio
async def test_missing_user_returns_401(monkeypatch):
    session = {"user_id": "user-missing"}
    find_session = AsyncMock(return_value=session)
    users = MagicMock()
    users.find_one = AsyncMock(return_value=None)
    database = MagicMock()
    database.__getitem__.return_value = users
    monkeypatch.setattr(dependencies, "find_active_session", find_session)
    monkeypatch.setattr(dependencies, "get_database", lambda: database)

    with pytest.raises(HTTPException) as exc:
        await dependencies.get_current_user(
            make_request({"shashin_session": "missing-user-session"})
        )

    assert exc.value.status_code == 401
    users.find_one.assert_awaited_once_with({"_id": "user-missing", "is_active": True})


@pytest.mark.asyncio
async def test_authenticated_session_is_attached_to_request_state(monkeypatch):
    session = {"user_id": "user-state", "session_marker": "expected"}
    user = {"_id": "user-state", "is_active": True}
    find_session = AsyncMock(return_value=session)
    users = MagicMock()
    users.find_one = AsyncMock(return_value=user)
    database = MagicMock()
    database.__getitem__.return_value = users
    monkeypatch.setattr(dependencies, "find_active_session", find_session)
    monkeypatch.setattr(dependencies, "get_database", lambda: database)

    request = make_request({"shashin_session": "state-token"})
    await dependencies.get_current_user(request)

    assert request.state.auth_session is session
