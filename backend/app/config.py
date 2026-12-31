
"""Centralized runtime configuration for SHASHIN."""

import ipaddress
import os
from urllib.parse import urlsplit


SUPPORTED_APP_ENVS = {"development", "production"}


def _read_app_env() -> str:
    raw_value = os.getenv("APP_ENV")

    if raw_value is None or not raw_value.strip():
        raise RuntimeError(
            "APP_ENV is required. Set it to 'development' or 'production'."
        )

    app_env = raw_value.strip().lower()

    if app_env not in SUPPORTED_APP_ENVS:
        raise RuntimeError(
            "Invalid APP_ENV. Supported values are 'development' or 'production'."
        )

    return app_env


def _read_cookie_secure(app_env: str) -> bool:
    raw_value = os.getenv("COOKIE_SECURE")

    if raw_value is None:
        if app_env == "development":
            return False

        raise RuntimeError(
            "COOKIE_SECURE must be explicitly set to 'true' in production."
        )

    normalized = raw_value.strip().lower()

    if normalized not in {"true", "false"}:
        raise RuntimeError(
            "Invalid COOKIE_SECURE. Use only 'true' or 'false'."
        )

    secure = normalized == "true"

    if app_env == "production" and not secure:
        raise RuntimeError(
            "COOKIE_SECURE=true is required when APP_ENV=production."
        )

    return secure


def get_cookie_samesite() -> str:
    app_env = _read_app_env()
    raw_value = os.getenv("COOKIE_SAMESITE")

    value = (
        raw_value
        or ("none" if app_env == "production" else "lax")
    ).strip().lower()

    if value not in {"lax", "strict", "none"}:
        raise RuntimeError(
            "COOKIE_SAMESITE must be one of: lax, strict, none."
        )

    if app_env == "production" and value != "none":
        raise RuntimeError(
            "COOKIE_SAMESITE=none is required for the approved "
            "cross-site Vercel/Render deployment."
        )

    if value == "none" and not _read_cookie_secure(app_env):
        raise RuntimeError(
            "COOKIE_SAMESITE=none requires COOKIE_SECURE=true."
        )

    return value


def _is_localhost_or_loopback(hostname: str) -> bool:
    normalized = hostname.rstrip(".").lower()

    if normalized == "localhost" or normalized.endswith(".localhost"):
        return True

    try:
        return ipaddress.ip_address(normalized).is_loopback
    except ValueError:
        return False


def allowed_origins() -> set[str]:
    """Return the exact frontend origins allowed to access the backend."""
    app_env = _read_app_env()
    raw_value = os.getenv("FRONTEND_ORIGINS")

    if raw_value is None or not raw_value.strip():
        if app_env == "production":
            raise RuntimeError(
                "FRONTEND_ORIGINS is required in production. "
                "Set it to your exact HTTPS frontend origin(s)."
            )

        return {
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        }

    origins: set[str] = set()

    for item in raw_value.split(","):
        origin = item.strip()

        if not origin:
            raise RuntimeError(
                "FRONTEND_ORIGINS contains an empty origin entry."
            )

        if any(character.isspace() for character in origin):
            raise RuntimeError(
                f"Invalid frontend origin: {origin!r}. "
                "Whitespace is not permitted inside an origin."
            )

        if "*" in origin or "\\" in origin:
            raise RuntimeError(
                f"Invalid frontend origin: {origin!r}."
            )

        try:
            parsed = urlsplit(origin)
            hostname = parsed.hostname
            port = parsed.port
        except ValueError as error:
            raise RuntimeError(
                f"Invalid frontend origin or port: {origin!r}."
            ) from error

        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path
            or parsed.query
            or parsed.fragment
        ):
            raise RuntimeError(
                f"Invalid frontend origin: {origin!r}. "
                "Use only scheme, hostname, and optional port. "
                "Paths, query strings, fragments, and credentials "
                "are not permitted."
            )

        if port is not None and not 1 <= port <= 65535:
            raise RuntimeError(
                f"Invalid port in frontend origin: {origin!r}."
            )

        if (
            hostname.startswith(".")
            or hostname.endswith(".")
            or ".." in hostname
            or "%" in hostname
        ):
            raise RuntimeError(
                f"Invalid hostname in frontend origin: {origin!r}."
            )

        if app_env == "production":
            if parsed.scheme != "https":
                raise RuntimeError(
                    "All FRONTEND_ORIGINS must use HTTPS in production."
                )

            if _is_localhost_or_loopback(hostname):
                raise RuntimeError(
                    "Localhost and loopback origins are not permitted in production."
                )

        origins.add(origin)

    if not origins:
        raise RuntimeError(
            "At least one FRONTEND_ORIGINS entry is required."
        )

    return origins


def validate_frontend_origins() -> None:
    allowed_origins()


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name)

    try:
        value = int(raw) if raw is not None else default
    except (TypeError, ValueError) as error:
        raise RuntimeError(
            f"{name} must be a positive integer."
        ) from error

    if value < 1:
        raise RuntimeError(
            f"{name} must be a positive integer."
        )

    return value


def get_max_upload_size_bytes() -> int:
    return _positive_int("MAX_UPLOAD_SIZE_BYTES", 52_428_800)


def get_max_storage_bytes() -> int:
    return _positive_int("MAX_STORAGE_BYTES", 2_147_483_648)


def get_max_image_pixels() -> int:
    return _positive_int("MAX_IMAGE_PIXELS", 40_000_000)


def get_max_ai_request_bytes() -> int:
    return _positive_int("MAX_AI_REQUEST_BYTES", 65_536)


def get_ai_rate_limit_requests() -> int:
    return _positive_int("AI_RATE_LIMIT_REQUESTS", 10)


def get_ai_rate_limit_window_seconds() -> int:
    return _positive_int("AI_RATE_LIMIT_WINDOW_SECONDS", 60)


def validate_config() -> None:
    app_env = _read_app_env()

    _read_cookie_secure(app_env)
    get_cookie_samesite()
    validate_frontend_origins()

    get_max_upload_size_bytes()
    get_max_storage_bytes()
    get_max_image_pixels()
    get_max_ai_request_bytes()
    get_ai_rate_limit_requests()
    get_ai_rate_limit_window_seconds()


def get_cookie_secure() -> bool:
    return _read_cookie_secure(_read_app_env())
