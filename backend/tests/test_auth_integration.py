"""
Integration tests for SHASHIN authentication routes.

These tests exercise the real FastAPI auth router, dependencies, password
verification, CSRF validation, and session service against an in-memory
MongoDB-compatible test double. No real MongoDB client or Gemini request is
permitted.
"""
from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError


FRONTEND_ORIGIN = "http://localhost:3000"
REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
ME_URL = "/api/v1/auth/me"
LOGOUT_URL = "/api/v1/auth/logout"


class InMemoryCollection:
    """Small async collection substitute for the auth routes' MongoDB calls."""

    def __init__(self, unique_fields=()):
        self.documents = []
        self.unique_fields = tuple(unique_fields)
        self.index_calls = []

    async def create_index(self, *args, **kwargs):
        self.index_calls.append((args, kwargs))
        return kwargs.get("name", args[0] if args else "test_index")

    async def insert_one(self, document):
        stored = deepcopy(document)
        for field in self.unique_fields:
            value = stored.get(field)
            if value is not None and any(item.get(field) == value for item in self.documents):
                raise DuplicateKeyError(f"Duplicate value for {field}")
        stored.setdefault("_id", f"test-id-{len(self.documents) + 1}")
        self.documents.append(stored)
        return SimpleNamespace(inserted_id=stored["_id"])

    async def find_one(self, query):
        for document in self.documents:
            if self._matches(document, query):
                return document
        return None

    async def update_one(self, query, update):
        for document in self.documents:
            if self._matches(document, query):
                for key, value in update.get("$set", {}).items():
                    document[key] = value
                return SimpleNamespace(matched_count=1, modified_count=1)
        return SimpleNamespace(matched_count=0, modified_count=0)

    @staticmethod
    def _matches(document, query):
        for key, expected in query.items():
            actual = document.get(key)
            if isinstance(expected, dict):
                if "$gt" in expected:
                    if actual is None or not actual > expected["$gt"]:
                        return False
                else:
                    return False
            elif actual != expected:
                return False
        return True


class InMemoryDatabase:
    def __init__(self):
        self.collections = {
            "users": InMemoryCollection(unique_fields=("email",)),
            "sessions": InMemoryCollection(unique_fields=("token_hash",)),
        }

    def __getitem__(self, name):
        return self.collections[name]


@pytest.fixture
def auth_test_environment(monkeypatch):
    """
    Run the real app lifespan and auth routes while redirecting every
    imported database accessor to a per-test in-memory database.
    """
    import app.main as main
    import app.database.connection as connection
    import app.auth.routes as auth_routes
    import app.auth.dependencies as auth_dependencies
    import app.services.session_service as session_service

    database = InMemoryDatabase()

    # The routes module imported get_database directly, so patch that
    # reference as well as the accessors used by dependencies and sessions.
    monkeypatch.setattr(auth_routes, "get_database", lambda: database)
    monkeypatch.setattr(auth_dependencies, "get_database", lambda: database)
    monkeypatch.setattr(session_service, "get_database", lambda: database)
    monkeypatch.setattr(connection, "get_database", lambda: database)

    # Fail closed if startup ever attempts to instantiate/connect a real client.
    def forbidden_real_database(*args, **kwargs):
        raise AssertionError("Real MongoDB access is forbidden in auth integration tests.")

    monkeypatch.setattr(connection, "AsyncMongoClient", forbidden_real_database)

    # Replace only the network connection lifecycle. Keep the real
    # ensure_auth_indexes() call; it now targets the in-memory collections.
    async def isolated_connect():
        return database

    async def isolated_close():
        return None

    monkeypatch.setattr(main, "connect_to_mongodb", isolated_connect)
    monkeypatch.setattr(main, "close_mongodb_connection", isolated_close)

    # Authentication tests must never enter AI routes. Make accidental
    # invocation fail immediately instead of reaching a provider.
    def forbidden_ai_call(*args, **kwargs):
        raise AssertionError("Gemini/AI calls are forbidden in auth integration tests.")

    monkeypatch.setattr(main, "generate_ai_coaching", forbidden_ai_call)
    monkeypatch.setattr(main, "answer_photo_question", forbidden_ai_call)

    return main.app, database


@pytest.fixture
def auth_client(auth_test_environment, monkeypatch):
    import os

    app, database = auth_test_environment
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("FRONTEND_ORIGINS", FRONTEND_ORIGIN)

    # Entering TestClient runs the actual lifespan. connect_to_mongodb is
    # isolated above, and ensure_auth_indexes uses the in-memory database.
    with TestClient(app) as client:
        yield client, database


def register_user(client, email="photographer@example.com", password="StrongPass123!"):
    return client.post(
        REGISTER_URL,
        headers={"Origin": FRONTEND_ORIGIN},
        json={
            "display_name": "Test Photographer",
            "email": email,
            "password": password,
        },
    )


def test_registration_creates_user_and_authenticated_session(auth_client):
    client, database = auth_client

    response = register_user(client)

    assert response.status_code == 201
    assert response.json()["status"] == "success"
    assert response.json()["user"]["email"] == "photographer@example.com"
    assert len(database["users"].documents) == 1
    assert len(database["sessions"].documents) == 1
    assert client.get(ME_URL).status_code == 200


def test_duplicate_registration_returns_409(auth_client):
    client, database = auth_client

    first = register_user(client)
    duplicate = register_user(client)

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert len(database["users"].documents) == 1
    assert len(database["sessions"].documents) == 1


def test_login_with_valid_credentials_creates_session(auth_client):
    client, database = auth_client
    register = register_user(client)
    assert register.status_code == 201

    client.cookies.clear()
    response = client.post(
        LOGIN_URL,
        headers={"Origin": FRONTEND_ORIGIN},
        json={"email": "photographer@example.com", "password": "StrongPass123!"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert len(database["sessions"].documents) == 2
    assert client.get(ME_URL).status_code == 200


def test_login_with_invalid_password_returns_401(auth_client):
    client, database = auth_client
    assert register_user(client).status_code == 201
    client.cookies.clear()

    response = client.post(
        LOGIN_URL,
        headers={"Origin": FRONTEND_ORIGIN},
        json={"email": "photographer@example.com", "password": "WrongPassword!"},
    )

    assert response.status_code == 401
    assert len(database["sessions"].documents) == 1


def test_session_and_csrf_cookie_security_properties(auth_client):
    client, _ = auth_client
    response = register_user(client)

    assert response.status_code == 201
    cookie_headers = response.headers.get_list("set-cookie")
    session_header = next(item for item in cookie_headers if item.startswith("shashin_session="))
    csrf_header = next(item for item in cookie_headers if item.startswith("shashin_csrf="))

    assert "httponly" in session_header.lower()
    assert "httponly" not in csrf_header.lower()
    assert "samesite=lax" in session_header.lower()
    assert "samesite=lax" in csrf_header.lower()
    assert "path=/" in session_header.lower()
    assert "path=/" in csrf_header.lower()


def test_authenticated_me_returns_current_user(auth_client):
    client, _ = auth_client
    assert register_user(client).status_code == 201

    response = client.get(ME_URL)

    assert response.status_code == 200
    assert response.json()["user"]["email"] == "photographer@example.com"


def test_unauthenticated_me_returns_401(auth_client):
    client, _ = auth_client

    response = client.get(ME_URL)

    assert response.status_code == 401


def test_logout_with_valid_csrf_revokes_session_and_me_returns_401(auth_client):
    client, database = auth_client
    registration = register_user(client)
    assert registration.status_code == 201

    session_token = client.cookies.get("shashin_session")
    csrf_token = client.cookies.get("shashin_csrf")
    assert session_token and csrf_token
    session_document = database["sessions"].documents[0]
    assert session_document["revoked_at"] is None

    response = client.post(
        LOGOUT_URL,
        headers={
            "Origin": FRONTEND_ORIGIN,
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 200
    assert session_document["revoked_at"] is not None
    assert client.get(ME_URL).status_code == 401


@pytest.mark.parametrize(
    "csrf_header",
    [None, "incorrect-csrf-token"],
    ids=["missing-csrf", "invalid-csrf"],
)
def test_logout_without_valid_csrf_is_rejected_and_session_remains_active(
    auth_client, csrf_header
):
    client, database = auth_client
    assert register_user(client).status_code == 201

    session_document = database["sessions"].documents[0]
    headers = {"Origin": FRONTEND_ORIGIN}
    if csrf_header is not None:
        headers["X-CSRF-Token"] = csrf_header

    response = client.post(LOGOUT_URL, headers=headers)

    assert response.status_code == 403
    assert session_document["revoked_at"] is None
    assert client.get(ME_URL).status_code == 200


def test_logout_rejects_unapproved_origin(auth_client):
    client, database = auth_client
    assert register_user(client).status_code == 201
    session_document = database["sessions"].documents[0]
    csrf_token = client.cookies.get("shashin_csrf")

    response = client.post(
        LOGOUT_URL,
        headers={
            "Origin": "https://untrusted.example",
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 403
    assert session_document["revoked_at"] is None
    assert client.get(ME_URL).status_code == 200

def test_logout_rejects_origin_with_trailing_slash(auth_client):
    client, database = auth_client
    assert register_user(client).status_code == 201

    session_document = database["sessions"].documents[0]
    csrf_token = client.cookies.get("shashin_csrf")

    response = client.post(
        LOGOUT_URL,
        headers={
            "Origin": f"{FRONTEND_ORIGIN}/",
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 403
    assert session_document["revoked_at"] is None
    assert client.get(ME_URL).status_code == 200


@pytest.mark.asyncio
async def test_lifespan_rejects_invalid_config_before_database_connection(monkeypatch):
    """Invalid configuration must stop startup before MongoDB initialization."""
    from unittest.mock import AsyncMock

    import app.main as main

    def reject_configuration():
        raise RuntimeError("Invalid test configuration")

    connect_mock = AsyncMock()

    monkeypatch.setattr(main, "validate_config", reject_configuration)
    monkeypatch.setattr(main, "connect_to_mongodb", connect_mock)

    with pytest.raises(RuntimeError, match="Invalid test configuration"):
        async with main.lifespan(main.app):
            pass

    connect_mock.assert_not_awaited()


def test_auth_responses_provide_stable_csrf_token_for_cross_origin_frontend(auth_client):
    client, database = auth_client
    registration = register_user(client)
    assert registration.status_code == 201
    first_token = registration.json().get("csrf_token")
    assert first_token

    me_response = client.get(ME_URL)
    assert me_response.status_code == 200
    refreshed_token = me_response.json().get("csrf_token")
    assert refreshed_token and refreshed_token == first_token
    from app.auth.security import hash_token
    assert database["sessions"].documents[0]["csrf_token_hash"] == hash_token(refreshed_token)
    assert client.cookies.get("shashin_csrf") == refreshed_token


def test_photo_and_ai_endpoints_reject_unauthenticated_requests(auth_client):
    client, _ = auth_client
    upload = client.post("/api/v1/photos/upload", files={"file": ("photo.jpg", b"not-an-image", "image/jpeg")})
    inspect = client.post("/api/v1/photos/inspect", files={"file": ("photo.jpg", b"not-an-image", "image/jpeg")})
    ask = client.post("/api/v1/ai/ask", json={"question": "What should I improve?", "analysis_data": {}})
    assert upload.status_code == 401
    assert inspect.status_code == 401
    assert ask.status_code == 401


def test_photo_upload_requires_origin_and_csrf_after_authentication(auth_client):
    client, _ = auth_client
    assert register_user(client).status_code == 201
    image_bytes = b"not-validated-because-csrf-is-checked-first"
    missing_csrf = client.post(
        "/api/v1/photos/upload",
        headers={"Origin": FRONTEND_ORIGIN},
        files={"file": ("photo.jpg", image_bytes, "image/jpeg")},
    )
    bad_origin = client.post(
        "/api/v1/photos/upload",
        headers={"Origin": "https://untrusted.example", "X-CSRF-Token": client.cookies.get("shashin_csrf", "")},
        files={"file": ("photo.jpg", image_bytes, "image/jpeg")},
    )
    assert missing_csrf.status_code == 403
    assert bad_origin.status_code == 403


def test_ai_question_requires_origin_and_csrf_after_authentication(auth_client):
    client, _ = auth_client
    assert register_user(client).status_code == 201
    response = client.post(
        "/api/v1/ai/ask",
        headers={"Origin": FRONTEND_ORIGIN},
        json={"question": "What should I improve?", "analysis_data": {}},
    )
    assert response.status_code == 403


def test_authenticated_photo_upload_succeeds_with_valid_csrf(auth_client, monkeypatch, tmp_path):
    from io import BytesIO
    from PIL import Image
    import app.main as main

    client, _ = auth_client
    registration = register_user(client)
    assert registration.status_code == 201
    csrf_token = registration.json()["csrf_token"]
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(main, "inspect_photo", lambda path: {
        "message": "Photo inspected successfully",
        "image": {"format": "PNG", "width": 8, "height": 8, "aspect_ratio": 1.0},
        "exif": {},
        "metrics": {},
        "exposure": {},
        "analysis": {},
        "ai_coaching": {"status": "pending", "coaching": None},
    })
    image = BytesIO()
    Image.new("RGB", (8, 8), (10, 20, 30)).save(image, format="PNG")
    response = client.post(
        "/api/v1/photos/upload",
        headers={"Origin": FRONTEND_ORIGIN, "X-CSRF-Token": csrf_token},
        files={"file": ("camera.png", image.getvalue(), "image/png")},
    )
    assert response.status_code == 200
    assert response.json()["filename"] == "camera.png"
    assert len(list(tmp_path.iterdir())) == 1


def test_authenticated_ask_shashin_succeeds_with_valid_csrf(auth_client, monkeypatch):
    import app.main as main

    client, _ = auth_client
    registration = register_user(client)
    assert registration.status_code == 201
    csrf_token = registration.json()["csrf_token"]
    monkeypatch.setattr(main, "answer_photo_question", lambda **kwargs: {
        "status": "success", "answer": "Try a controlled exposure test."
    })
    main._ai_rate_events.clear()
    response = client.post(
        "/api/v1/ai/ask",
        headers={"Origin": FRONTEND_ORIGIN, "X-CSRF-Token": csrf_token},
        json={"question": "What should I improve?", "analysis_data": {"metrics": {"brightness": 100}}},
    )
    assert response.status_code == 200
    assert response.json() == {"status": "success", "answer": "Try a controlled exposure test."}



def test_ask_shashin_rejects_oversized_json_body(auth_client, monkeypatch):
    import app.main as main

    client, _ = auth_client
    registration = register_user(client)
    assert registration.status_code == 201

    csrf_token = registration.json()["csrf_token"]
    monkeypatch.setattr(main, "get_max_ai_request_bytes", lambda: 128)

    response = client.post(
        "/api/v1/ai/ask",
        content=(b"{" + b" " * 256 + b"}"),
        headers={
            "Origin": FRONTEND_ORIGIN,
            "X-CSRF-Token": csrf_token,
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 413
