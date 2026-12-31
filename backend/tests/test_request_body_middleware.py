import pytest
from fastapi import HTTPException

import app.main as main


@pytest.mark.asyncio
async def test_unauthenticated_request_is_rejected_before_body_read(monkeypatch):
    async def reject(_request):
        raise HTTPException(status_code=401, detail="Authentication required.")

    monkeypatch.setattr(main, "get_current_user", reject)
    app_called = False
    receive_called = False

    async def inner_app(scope, receive, send):
        nonlocal app_called
        app_called = True

    async def receive():
        nonlocal receive_called
        receive_called = True
        return {"type": "http.request", "body": b"private", "more_body": False}

    sent = []
    async def send(message):
        sent.append(message)

    middleware = main.RequestBodyLimitMiddleware(inner_app)
    scope = {"type": "http", "method": "POST", "path": "/api/v1/ai/ask", "headers": []}
    await middleware(scope, receive, send)

    assert not app_called
    assert not receive_called
    assert sent[0]["status"] == 401


@pytest.mark.asyncio
async def test_streamed_body_limit_rejects_chunked_overflow(monkeypatch):
    async def allow(_request):
        return {"_id": "test-user"}

    monkeypatch.setattr(main, "get_current_user", allow)
    monkeypatch.setattr(main, "require_csrf", lambda _request: None)
    monkeypatch.setattr(main, "get_max_ai_request_bytes", lambda: 5)
    chunks = iter([
        {"type": "http.request", "body": b"123", "more_body": True},
        {"type": "http.request", "body": b"456", "more_body": True},
    ])

    async def receive():
        return next(chunks)

    async def inner_app(scope, limited_receive, send):
        await limited_receive()
        await limited_receive()

    sent = []
    async def send(message):
        sent.append(message)

    middleware = main.RequestBodyLimitMiddleware(inner_app)
    scope = {"type": "http", "method": "POST", "path": "/api/v1/ai/ask", "headers": []}
    await middleware(scope, receive, send)
    assert sent[0]["status"] == 413
