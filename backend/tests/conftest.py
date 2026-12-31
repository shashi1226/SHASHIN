"""Shared, fail-closed fixtures for SHASHIN authentication tests.

These fixtures never create a MongoDB client or connect to MongoDB Atlas.
Tests that need database access must request the in-memory ``isolated_database``
fixture explicitly.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest


def _blocked_database_access():
    raise RuntimeError(
        "Real MongoDB access is disabled in the SHASHIN test suite. "
        "Use the isolated_database fixture."
    )


@pytest.fixture(autouse=True)
def block_real_mongodb(monkeypatch):
    """Block application startup and database access for every test."""
    # Imports happen only when a test actually runs, not during collection.
    import app.database.connection as connection
    import app.services.session_service as session_service
    import app.auth.dependencies as auth_dependencies

    # Prevent connection startup from constructing a real AsyncMongoClient.
    monkeypatch.setattr(
        connection,
        "connect_to_mongodb",
        _blocked_database_access,
    )
    monkeypatch.setattr(
        connection,
        "AsyncMongoClient",
        _blocked_database_access,
    )

    # Fail closed if application code requests a database without the
    # explicitly requested in-memory fixture.
    monkeypatch.setattr(
        session_service,
        "get_database",
        _blocked_database_access,
    )
    monkeypatch.setattr(
        auth_dependencies,
        "get_database",
        _blocked_database_access,
    )


@pytest.fixture
def isolated_database(monkeypatch):
    """Provide async-mock users/sessions collections without a real database."""
    import app.services.session_service as session_service
    import app.auth.dependencies as auth_dependencies

    users = MagicMock(name="isolated_users_collection")
    users.create_index = AsyncMock()
    users.find_one = AsyncMock(return_value=None)
    users.insert_one = AsyncMock()
    users.update_one = AsyncMock()

    sessions = MagicMock(name="isolated_sessions_collection")
    sessions.create_index = AsyncMock()
    sessions.find_one = AsyncMock(return_value=None)
    sessions.insert_one = AsyncMock()
    sessions.update_one = AsyncMock()

    database = MagicMock(name="isolated_auth_database")
    database.__getitem__.side_effect = {
        "users": users,
        "sessions": sessions,
    }.__getitem__

    # Patch the names used by the application modules. The connection module's
    # real get_database() is never called by these fixtures.
    monkeypatch.setattr(session_service, "get_database", lambda: database)
    monkeypatch.setattr(auth_dependencies, "get_database", lambda: database)

    return {
        "database": database,
        "users": users,
        "sessions": sessions,
    }
