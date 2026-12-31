"""
Replacement configuration tests for SHASHIN Phase 2.

This is a newly reconstructed test file.
It is NOT the recovered original test_config.py.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.config import allowed_origins, get_cookie_secure, validate_config


@pytest.fixture(autouse=True)
def clean_config_environment(monkeypatch):
    """Keep configuration environment variables isolated per test."""
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("COOKIE_SECURE", raising=False)
    monkeypatch.delenv("COOKIE_SAMESITE", raising=False)
    monkeypatch.delenv("FRONTEND_ORIGINS", raising=False)


def test_production_accepts_multiple_https_origins(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv(
        "FRONTEND_ORIGINS",
        "https://shashin.vercel.app,https://preview.vercel.app",
    )
    assert allowed_origins() == {
        "https://shashin.vercel.app",
        "https://preview.vercel.app",
    }


@pytest.mark.parametrize(
    "origin",
    [
        "http://shashin.vercel.app",
        "http://localhost:3000",
        "https://localhost:3000",
        "https://127.0.0.1:3000",
        "https://shashin.vercel.app/",
        "https://shashin.vercel.app/path",
        "https://shashin.vercel.app?query=1",
        "https://shashin.vercel.app#fragment",
        "https://*.vercel.app",
        "not-a-valid-origin",
    ],
)
def test_production_rejects_invalid_frontend_origins(monkeypatch, origin):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("FRONTEND_ORIGINS", origin)

    with pytest.raises(RuntimeError):
        allowed_origins()


def test_production_rejects_missing_frontend_origins(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("FRONTEND_ORIGINS", raising=False)

    with pytest.raises(RuntimeError, match="FRONTEND_ORIGINS"):
        allowed_origins()

def test_development_defaults_cookie_secure_to_false(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    assert get_cookie_secure() is False


def test_development_accepts_explicit_false(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    assert get_cookie_secure() is False


def test_development_accepts_explicit_true(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    assert get_cookie_secure() is True


def test_production_accepts_cookie_secure_true(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    assert get_cookie_secure() is True


def test_production_rejects_missing_cookie_secure(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(RuntimeError):
        get_cookie_secure()


def test_production_rejects_cookie_secure_false(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    with pytest.raises(RuntimeError):
        get_cookie_secure()


def test_missing_app_env_is_rejected():
    with pytest.raises(RuntimeError, match="APP_ENV"):
        validate_config()


def test_invalid_app_env_is_rejected(monkeypatch):
    monkeypatch.setenv("APP_ENV", "staging")
    with pytest.raises(RuntimeError, match="APP_ENV"):
        validate_config()


def test_invalid_cookie_secure_values_are_rejected(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")

    for invalid_value in ("", "yes", "1", "no", "invalid"):
        monkeypatch.setenv("COOKIE_SECURE", invalid_value)

        with pytest.raises(RuntimeError, match="COOKIE_SECURE"):
            validate_config()


def test_cookie_secure_parsing_is_case_insensitive(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("COOKIE_SECURE", "TrUe")
    assert get_cookie_secure() is True


def test_app_env_parsing_is_case_insensitive(monkeypatch):
    monkeypatch.setenv("APP_ENV", "DEVELOPMENT")
    assert get_cookie_secure() is False


def test_module_import_does_not_validate_configuration():
    project_root = Path(__file__).resolve().parents[1]

    environment = os.environ.copy()
    environment.pop("APP_ENV", None)
    environment.pop("COOKIE_SECURE", None)

    result = subprocess.run(
        [sys.executable, "-c", "import app.config"],
        cwd=project_root,
        env=environment,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode == 0, result.stderr


def test_get_cookie_secure_returns_boolean(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")

    for value, expected in (
        ("true", True),
        ("false", False),
    ):
        monkeypatch.setenv("COOKIE_SECURE", value)
        assert get_cookie_secure() is expected


def test_validation_raises_runtime_error_for_invalid_configuration(
    monkeypatch,
):
    monkeypatch.setenv("APP_ENV", "invalid-environment")

    with pytest.raises(RuntimeError):
        validate_config()


def test_development_validation_succeeds_with_defaults(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    validate_config()


def test_production_validation_succeeds_with_secure_cookie(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("COOKIE_SAMESITE", "none")
    monkeypatch.setenv("FRONTEND_ORIGINS", "https://shashin-test.vercel.app")
    validate_config()


def test_environment_is_restored_after_test(monkeypatch):
    # Verify that temporary environment changes are restored
    # when a monkeypatch context ends.
    with monkeypatch.context() as context:
        context.setenv("APP_ENV", "development")
        context.setenv("COOKIE_SECURE", "true")

        assert os.environ["APP_ENV"] == "development"
        assert os.environ["COOKIE_SECURE"] == "true"

    assert "APP_ENV" not in os.environ
    assert "COOKIE_SECURE" not in os.environ


def test_production_cookie_samesite_defaults_to_none(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.delenv("COOKIE_SAMESITE", raising=False)
    from app.config import get_cookie_samesite
    assert get_cookie_samesite() == "none"


def test_production_rejects_lax_cookie_samesite(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("COOKIE_SAMESITE", "lax")
    from app.config import get_cookie_samesite
    with pytest.raises(RuntimeError, match="COOKIE_SAMESITE=none"):
        get_cookie_samesite()


def test_cookie_samesite_none_requires_secure_cookie(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("COOKIE_SAMESITE", "none")
    from app.config import get_cookie_samesite
    with pytest.raises(RuntimeError, match="requires COOKIE_SECURE=true"):
        get_cookie_samesite()


@pytest.mark.parametrize("name", [
    "MAX_UPLOAD_SIZE_BYTES", "MAX_STORAGE_BYTES", "MAX_IMAGE_PIXELS",
    "MAX_AI_REQUEST_BYTES", "AI_RATE_LIMIT_REQUESTS", "AI_RATE_LIMIT_WINDOW_SECONDS",
])
def test_security_limits_reject_non_positive_values(monkeypatch, name):
    from app import config
    monkeypatch.setenv(name, "0")
    getter = {
        "MAX_UPLOAD_SIZE_BYTES": config.get_max_upload_size_bytes,
        "MAX_STORAGE_BYTES": config.get_max_storage_bytes,
        "MAX_IMAGE_PIXELS": config.get_max_image_pixels,
        "MAX_AI_REQUEST_BYTES": config.get_max_ai_request_bytes,
        "AI_RATE_LIMIT_REQUESTS": config.get_ai_rate_limit_requests,
        "AI_RATE_LIMIT_WINDOW_SECONDS": config.get_ai_rate_limit_window_seconds,
    }[name]
    with pytest.raises(RuntimeError, match=name):
        getter()


def test_production_cookie_settings_are_secure_and_cross_site(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("COOKIE_SAMESITE", "none")
    from app.auth.routes import _cookie_settings
    settings = _cookie_settings()
    assert settings["secure"] is True
    assert settings["samesite"] == "none"
    assert settings["httponly"] is True
