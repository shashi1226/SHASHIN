from fastapi import FastAPI, UploadFile, File, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from contextlib import asynccontextmanager

from app.config import (
    validate_config,
    get_max_upload_size_bytes,
    get_max_storage_bytes,
    get_max_image_pixels,
    get_max_ai_request_bytes,
    get_ai_rate_limit_requests,
    get_ai_rate_limit_window_seconds,
)

from app.database.connection import (
    connect_to_mongodb,
    ping_mongodb,
    close_mongodb_connection,
)
from app.auth.routes import router as auth_router
from app.auth.dependencies import (
    allowed_origins,
    get_current_user,
    require_csrf,
    require_authenticated_csrf,
)
from app.services.session_service import ensure_auth_indexes

from PIL import Image, ImageStat, ImageFilter

import exifread

import os
import uuid
import json
import time
import logging
import tempfile
import warnings
import threading
from collections import defaultdict, deque
import asyncio

from fractions import Fraction
from pathlib import Path

from app.ai_coach import generate_ai_coaching, answer_photo_question

# ============================================================
# APPLICATION LIFESPAN
# ============================================================


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage MongoDB connection during application startup
    and shutdown.
    """

    # Validate deployment configuration before database initialization.
    validate_config()

    # Connect to MongoDB before accepting requests.
    await connect_to_mongodb()
    await ensure_auth_indexes()

    # Preserve the existing SHASHIN startup logging.
    await startup_event()

    try:
        yield

    finally:
        # Close MongoDB connection during shutdown.
        await close_mongodb_connection()


# ============================================================
# REQUEST BODY LIMIT FOR ASK SHASHIN
# ============================================================


class _RequestBodyTooLarge(Exception):
    """Raised when a streamed request exceeds its configured byte limit."""


class RequestBodyLimitMiddleware:
    """Authenticate first, then enforce a streaming body limit without spooling."""

    # Limit concurrent body parsing/processing so authenticated multipart uploads
    # cannot create an unbounded number of Starlette temporary upload files.
    _request_slots = asyncio.Semaphore(2)

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or scope.get("method") != "POST":
            await self.app(scope, receive, send)
            return

        path = scope.get("path")
        if path == "/api/v1/ai/ask":
            limit = get_max_ai_request_bytes()
        elif path in {"/api/v1/photos/upload", "/api/v1/photos/inspect"}:
            limit = get_max_upload_size_bytes() + 1_048_576
        else:
            await self.app(scope, receive, send)
            return

        # FastAPI parses multipart/JSON bodies before resolving endpoint
        # dependencies. Reject unauthenticated requests before that parsing can
        # create SpooledTemporaryFile instances or consume request bodies.
        from starlette.requests import Request as StarletteRequest
        auth_request = StarletteRequest(scope, receive=receive)
        try:
            await get_current_user(auth_request)
            require_csrf(auth_request)
        except HTTPException as error:
            response = JSONResponse(
                status_code=error.status_code,
                content={"detail": error.detail},
                headers=getattr(error, "headers", None),
            )
            await response(scope, receive, send)
            return

        content_length = next(
            (value.decode("latin-1") for key, value in scope.get("headers", []) if key.lower() == b"content-length"),
            None,
        )
        if content_length is not None:
            try:
                declared_length = int(content_length)
                if declared_length < 0 or declared_length > limit:
                    await self._too_large(send)
                    return
            except ValueError:
                await self._too_large(send)
                return

        total = 0
        response_started = False

        async def limited_receive():
            nonlocal total
            message = await receive()
            if message["type"] == "http.request":
                total += len(message.get("body", b""))
                if total > limit:
                    raise _RequestBodyTooLarge
            return message

        async def tracked_send(message):
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        await self._request_slots.acquire()
        try:
            await self.app(scope, limited_receive, tracked_send)
        except _RequestBodyTooLarge:
            # Multipart/JSON parsing completes before endpoint execution, so
            # overflow is normally detected before a response has started.
            if response_started:
                raise
            await self._too_large(send)
        finally:
            self._request_slots.release()

    @staticmethod
    async def _too_large(send):
        body = json.dumps({"detail": "Request body exceeds the configured limit."}).encode("utf-8")
        await send({
            "type": "http.response.start",
            "status": 413,
            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
        })
        await send({"type": "http.response.body", "body": body})


# ============================================================
# SHASHIN API
# ============================================================

app = FastAPI(
    title="SHASHIN API",
    version="0.1.0",
    description="AI Photography Coach backend",
    lifespan=lifespan,
)

# Authentication endpoints are isolated in their own router.
app.include_router(auth_router)
app.add_middleware(RequestBodyLimitMiddleware)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(allowed_origins()),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# DIRECTORIES
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

UPLOAD_DIR = BASE_DIR / "uploads"

UPLOAD_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


# ============================================================
# BASIC ROUTES
# ============================================================


@app.get("/")
def root():
    return {
        "message": "SHASHIN API is running",
        "version": "0.1.0",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "message": "SHASHIN backend is connected",
    }


# ============================================================
# DATABASE HEALTH CHECK
# ============================================================


@app.get("/health/database")
async def database_health():

    try:
        await ping_mongodb()

        return {
            "status": "healthy",
            "database": "connected",
            "message": "MongoDB connection is working",
        }

    except Exception:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "database": "disconnected",
                "message": "MongoDB connection check failed",
            },
        )


class AskShashinRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    analysis_data: dict


@app.post("/api/v1/ai/ask")
async def ask_shashin(
    payload: AskShashinRequest,
    request: Request,
    current_user: dict = Depends(require_authenticated_csrf),
):
    """Answer a photographer's question using the current photo analysis."""
    question = payload.question.strip()
    if not question:
        return JSONResponse(
            status_code=422,
            content={"status": "error", "error_code": "invalid_question", "message": "Please enter a question."},
        )

    try:
        analysis_size = len(json.dumps(payload.analysis_data, separators=(",", ":"), default=str).encode("utf-8"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Photo analysis data is invalid.")
    if analysis_size > get_max_ai_request_bytes() // 2:
        raise HTTPException(status_code=413, detail="Photo analysis data is too large.")

    enforce_ai_rate_limit(str(current_user.get("_id", "")), request.client.host if request.client else "unknown")

    result = await run_in_threadpool(
        answer_photo_question,
        question=question,
        analysis_data=payload.analysis_data,
    )

    if result.get("status") != "success":
        status_by_error = {
            "invalid_question": 422,
            "timeout": 504,
            "rate_limited": 429,
            "authentication_error": 502,
            "configuration_error": 502,
            "provider_unavailable": 503,
            "empty_response": 502,
            "provider_error": 502,
        }
        status_code = status_by_error.get(result.get("error_code"), 502)
        return JSONResponse(status_code=status_code, content=result)

    return result


# ============================================================
# GENERAL HELPERS
# ============================================================


def clamp_score(value):
    """
    Keep a score between 0 and 100.
    """

    if value is None:
        return 0

    return round(
        max(0, min(100, float(value))),
        1,
    )


def safe_float(value):
    """
    Convert a value into float when possible.
    """

    if value is None:
        return None

    try:
        return float(value)
    except (ValueError, TypeError):
        pass

    try:
        return float(Fraction(str(value)))
    except (
        ValueError,
        TypeError,
        ZeroDivisionError,
    ):
        return None


def format_number(value, decimals=2):
    """
    Format a numeric value for API output.
    """

    number = safe_float(value)

    if number is None:
        return None

    if number.is_integer():
        return int(number)

    return round(number, decimals)


# ============================================================
# EXIF VALUE FORMATTER
# ============================================================


def format_exif_value(value):
    """
    Convert ExifRead values into JSON-friendly values.
    """

    if value is None:
        return None

    # ExifRead Ratio
    if hasattr(value, "num") and hasattr(value, "den"):
        try:
            if value.den == 0:
                return None

            result = value.num / value.den

            if float(result).is_integer():
                return int(result)

            return round(float(result), 4)

        except Exception:
            return str(value)

    # List / tuple
    if isinstance(value, (list, tuple)):
        formatted = []

        for item in value:
            converted = format_exif_value(item)

            if converted is not None:
                formatted.append(converted)

        return formatted

    # Bytes
    if isinstance(value, bytes):
        try:
            return value.decode(
                "utf-8",
                errors="ignore",
            ).strip("\x00")
        except Exception:
            return str(value)

    # String
    return str(value).strip()


# ============================================================
# EXIF HELPERS
# ============================================================


def get_exif_tag(tags, possible_names):
    """
    Find the first matching ExifRead tag.
    """

    for name in possible_names:
        if name in tags:
            return tags[name]

    return None


def format_iso(value):
    """
    Format ISO value.
    """

    if value is None:
        return None

    number = safe_float(format_exif_value(value))

    if number is not None:
        return str(int(number))

    text = str(format_exif_value(value))

    return text


def format_aperture(value):
    """
    Convert EXIF aperture into f-number format.
    """

    if value is None:
        return None

    number = safe_float(format_exif_value(value))

    if number is not None:
        return f"f/{number:g}"

    text = str(format_exif_value(value))

    if text.startswith("f/"):
        return text

    return text


def format_shutter_speed(value):
    """
    Convert exposure time into readable shutter speed.
    """

    if value is None:
        return None

    raw = format_exif_value(value)

    number = safe_float(raw)

    if number is not None:

        if number == 0:
            return None

        if number < 1:
            denominator = round(1 / number)

            return f"1/{denominator}s"

        return f"{number:g}s"

    text = str(raw)

    # Example: "1/800"
    if "/" in text:
        return f"{text}s"

    return text


def format_focal_length(value):
    """
    Convert focal length into readable format.
    """

    if value is None:
        return None

    number = safe_float(format_exif_value(value))

    if number is not None:
        return f"{number:g}mm"

    return str(format_exif_value(value))


# ============================================================
# EXIF EXTRACTION
# ============================================================


def extract_exif(file_path):
    """
    Extract useful photography information using ExifRead.

    ExifRead is especially useful for camera RAW files such as
    Nikon NEF files.
    """

    exif = {
        "Make": None,
        "Model": None,
        "LensModel": None,
        "ISO": None,
        "Aperture": None,
        "ShutterSpeed": None,
        "FocalLength": None,
        "DateTimeOriginal": None,
    }

    try:

        with open(
            file_path,
            "rb",
        ) as image_file:

            tags = exifread.process_file(
                image_file,
                details=False,
            )

        make_value = get_exif_tag(
            tags,
            [
                "Image Make",
                "EXIF Make",
            ],
        )

        model_value = get_exif_tag(
            tags,
            [
                "Image Model",
                "EXIF Model",
            ],
        )

        lens_value = get_exif_tag(
            tags,
            [
                "EXIF LensModel",
                "MakerNote LensModel",
                "LensModel",
            ],
        )

        iso_value = get_exif_tag(
            tags,
            [
                "EXIF ISOSpeedRatings",
                "Image ISOSpeedRatings",
            ],
        )

        aperture_value = get_exif_tag(
            tags,
            [
                "EXIF FNumber",
                "Image FNumber",
            ],
        )

        shutter_value = get_exif_tag(
            tags,
            [
                "EXIF ExposureTime",
                "Image ExposureTime",
            ],
        )

        focal_value = get_exif_tag(
            tags,
            [
                "EXIF FocalLength",
                "Image FocalLength",
            ],
        )

        date_value = get_exif_tag(
            tags,
            [
                "EXIF DateTimeOriginal",
                "Image DateTime",
            ],
        )

        exif["Make"] = format_exif_value(make_value)

        exif["Model"] = format_exif_value(model_value)

        exif["LensModel"] = format_exif_value(lens_value)

        exif["ISO"] = format_iso(iso_value)

        exif["Aperture"] = format_aperture(aperture_value)

        exif["ShutterSpeed"] = format_shutter_speed(shutter_value)

        exif["FocalLength"] = format_focal_length(focal_value)

        exif["DateTimeOriginal"] = format_exif_value(date_value)

    except Exception as error:

        logging.getLogger("shashin.images").warning("EXIF extraction failed (%s).", type(error).__name__)

    return exif


# ============================================================
# IMAGE INFORMATION
# ============================================================


def extract_image_information(file_path):
    """
    Extract image format, dimensions and aspect ratio.
    """

    try:

        with Image.open(file_path) as image:

            width, height = image.size

            aspect_ratio = None

            if height:
                aspect_ratio = round(
                    width / height,
                    3,
                )

            return {
                "format": image.format,
                "width": width,
                "height": height,
                "aspect_ratio": aspect_ratio,
            }

    except Exception as error:

        logging.getLogger("shashin.images").warning("Image information extraction failed (%s).", type(error).__name__)

        return {
            "format": None,
            "width": None,
            "height": None,
            "aspect_ratio": None,
        }


# ============================================================
# IMAGE METRICS
# ============================================================


def calculate_image_metrics(image_path):
    """
    Calculate basic measurable image characteristics.

    These are measurements, not quality scores.
    """

    try:

        with Image.open(image_path) as original:

            # ------------------------------------------------
            # Convert image to RGB
            # ------------------------------------------------

            image = original.convert("RGB")

            # ------------------------------------------------
            # Resize for faster analysis
            # ------------------------------------------------

            max_dimension = 1200

            current_max = max(
                image.width,
                image.height,
            )

            if current_max > max_dimension:

                ratio = max_dimension / current_max

                new_size = (
                    int(image.width * ratio),
                    int(image.height * ratio),
                )

                image = image.resize(new_size)

            # ------------------------------------------------
            # Grayscale
            # ------------------------------------------------

            gray = image.convert("L")

            stat = ImageStat.Stat(gray)

            mean_brightness = stat.mean[0]

            # ------------------------------------------------
            # Contrast
            # ------------------------------------------------

            contrast = stat.stddev[0]

            # ------------------------------------------------
            # Saturation
            # ------------------------------------------------

            hsv = image.convert("HSV")

            hsv_stat = ImageStat.Stat(hsv)

            saturation = hsv_stat.mean[1]

            # ------------------------------------------------
            # Sharpness
            # ------------------------------------------------

            edges = gray.filter(ImageFilter.FIND_EDGES)

            edge_stat = ImageStat.Stat(edges)

            sharpness = edge_stat.mean[0]

            return {
                "brightness": round(
                    mean_brightness,
                    2,
                ),
                "contrast": round(
                    contrast,
                    2,
                ),
                "saturation": round(
                    saturation,
                    2,
                ),
                "sharpness": round(
                    sharpness,
                    2,
                ),
            }

    except Exception as error:

        logging.getLogger("shashin.images").warning("Image metrics calculation failed (%s).", type(error).__name__)

        return {
            "brightness": None,
            "contrast": None,
            "saturation": None,
            "sharpness": None,
        }


# ============================================================
# EXPOSURE METRICS
# ============================================================


def calculate_exposure_metrics(image_path):
    """
    Measure the percentage of pixels near:

    - darkest tonal range
    - brightest tonal range
    - middle tonal range
    """

    try:

        with Image.open(image_path) as original:

            image = original.convert("L")

            max_dimension = 1200

            current_max = max(
                image.width,
                image.height,
            )

            if current_max > max_dimension:

                ratio = max_dimension / current_max

                new_size = (
                    int(image.width * ratio),
                    int(image.height * ratio),
                )

                image = image.resize(new_size)

            histogram = image.histogram()

            total_pixels = sum(histogram)

            if total_pixels == 0:

                return {
                    "shadow_clipping": 0,
                    "highlight_clipping": 0,
                    "midtone_percentage": 0,
                }

            # ------------------------------------------------
            # Thresholds
            # ------------------------------------------------

            shadow_threshold = 20
            highlight_threshold = 235

            shadow_pixels = sum(histogram[: shadow_threshold + 1])

            highlight_pixels = sum(histogram[highlight_threshold:])

            midtone_pixels = total_pixels - shadow_pixels - highlight_pixels

            shadow_percentage = (shadow_pixels / total_pixels) * 100

            highlight_percentage = (highlight_pixels / total_pixels) * 100

            midtone_percentage = (midtone_pixels / total_pixels) * 100

            return {
                "shadow_clipping": round(
                    shadow_percentage,
                    2,
                ),
                "highlight_clipping": round(
                    highlight_percentage,
                    2,
                ),
                "midtone_percentage": round(
                    midtone_percentage,
                    2,
                ),
            }

    except Exception as error:

        logging.getLogger("shashin.images").warning("Exposure analysis failed (%s).", type(error).__name__)

        return {
            "shadow_clipping": None,
            "highlight_clipping": None,
            "midtone_percentage": None,
        }


# ============================================================
# PHOTO INTERPRETATION
# ============================================================


def interpret_photo(
    brightness,
    shadow_clipping,
    highlight_clipping,
    contrast,
    saturation,
    sharpness,
):
    """
    Generate simple rule-based photography observations.

    These are observations, not AI judgments.
    """

    observations = []
    possible_issues = []

    # --------------------------------------------------------
    # Brightness
    # --------------------------------------------------------

    if brightness is not None:

        if brightness < 55:

            observations.append("The average brightness falls within a darker range.")

        elif brightness > 200:

            observations.append("The average brightness is relatively high.")

        else:

            observations.append("The average brightness falls within a moderate range.")

    # --------------------------------------------------------
    # Shadows
    # --------------------------------------------------------

    if shadow_clipping is not None:

        if shadow_clipping >= 15:

            observations.append(
                "A noticeable portion of the image is concentrated near the darkest tonal range."
            )

            possible_issues.append("Some shadow detail may be difficult to recover.")

        elif shadow_clipping >= 8:

            observations.append(
                "Some darker areas are close to the shadow clipping range."
            )

    # --------------------------------------------------------
    # Highlights
    # --------------------------------------------------------

    if highlight_clipping is not None:

        if highlight_clipping >= 10:

            observations.append(
                "A significant portion of the image is near the brightest tonal range."
            )

            possible_issues.append("Some highlight detail may be difficult to recover.")

        elif highlight_clipping >= 3:

            observations.append(
                "Some bright areas are approaching the highlight clipping range."
            )

    # --------------------------------------------------------
    # Contrast
    # --------------------------------------------------------

    if contrast is not None:

        if contrast < 30:

            observations.append("The image has relatively low tonal contrast.")

        elif contrast > 100:

            observations.append("The image has relatively strong tonal contrast.")

    # --------------------------------------------------------
    # Saturation
    # --------------------------------------------------------

    if saturation is not None:

        if saturation > 150:

            observations.append(
                "The image contains relatively strong color saturation."
            )

        elif saturation < 20:

            observations.append("The image contains relatively low color saturation.")

    # --------------------------------------------------------
    # Sharpness
    # --------------------------------------------------------

    if sharpness is not None:

        if sharpness < 8:

            possible_issues.append(
                "The image may contain limited edge detail or appear soft."
            )

        elif sharpness >= 25:

            observations.append("The image contains relatively strong edge detail.")

    return {
        "observations": observations,
        "possible_issues": possible_issues,
    }


# ============================================================
# EXPOSURE EVALUATION
# ============================================================


def evaluate_exposure(
    brightness,
    shadow_clipping,
    highlight_clipping,
):
    """
    Convert exposure measurements into readable descriptions.
    """

    # --------------------------------------------------------
    # Highlight assessment
    # --------------------------------------------------------

    if highlight_clipping >= 10:

        exposure_assessment = "The image contains a high amount of highlight clipping."

    elif highlight_clipping >= 3:

        exposure_assessment = "The image contains some highlight clipping."

    else:

        exposure_assessment = "The image shows limited highlight clipping."

    # --------------------------------------------------------
    # Shadow assessment
    # --------------------------------------------------------

    if shadow_clipping >= 10:

        shadow_assessment = (
            "A significant portion of the image is near the darkest tonal range."
        )

    elif shadow_clipping >= 3:

        shadow_assessment = "Some pixels are concentrated near the darkest tonal range."

    else:

        shadow_assessment = "There is limited shadow clipping."

    # --------------------------------------------------------
    # Brightness assessment
    # --------------------------------------------------------

    if brightness < 55:

        brightness_assessment = "Average brightness is relatively low."

    elif brightness > 200:

        brightness_assessment = "Average brightness is relatively high."

    else:

        brightness_assessment = "Average brightness is within a moderate range."

    return {
        "exposure_assessment": exposure_assessment,
        "shadow_assessment": shadow_assessment,
        "brightness_assessment": brightness_assessment,
    }


# ============================================================
# CAMERA RECOMMENDATIONS
# ============================================================


def recommend_camera_settings(
    iso,
    aperture,
    shutter_speed,
    brightness,
    shadow_clipping,
    highlight_clipping,
):
    """
    Generate simple camera-setting suggestions.
    """

    recommendations = []

    # --------------------------------------------------------
    # ISO
    # --------------------------------------------------------

    if iso is not None:

        try:

            iso_value = float(iso)

            if iso_value >= 1600:

                recommendations.append(
                    {
                        "setting": "ISO",
                        "current": f"ISO {int(iso_value)}",
                        "recommendation": (
                            "If enough light is available, "
                            "try using a lower ISO to reduce "
                            "potential image noise."
                        ),
                        "reason": ("The current ISO is relatively high."),
                    }
                )

            elif iso_value >= 800:

                recommendations.append(
                    {
                        "setting": "ISO",
                        "current": f"ISO {int(iso_value)}",
                        "recommendation": (
                            "Consider lowering ISO if the " "available light allows it."
                        ),
                        "reason": (
                            "A lower ISO can help preserve " "cleaner image detail."
                        ),
                    }
                )

        except (
            ValueError,
            TypeError,
        ):
            pass

    # --------------------------------------------------------
    # Highlights
    # --------------------------------------------------------

    if highlight_clipping is not None:

        if highlight_clipping >= 5:

            recommendations.append(
                {
                    "setting": "Exposure",
                    "current": "Highlights are clipping",
                    "recommendation": (
                        "Consider reducing exposure slightly "
                        "or protecting the brightest areas."
                    ),
                    "reason": ("Highlight detail may be getting lost."),
                }
            )

    # --------------------------------------------------------
    # Shadows
    # --------------------------------------------------------

    if shadow_clipping is not None:

        if shadow_clipping >= 5:

            recommendations.append(
                {
                    "setting": "Exposure",
                    "current": "Shadows are clipping",
                    "recommendation": (
                        "Consider increasing exposure slightly "
                        "or adding light to the darker areas."
                    ),
                    "reason": ("Some shadow detail may be getting lost."),
                }
            )

    # --------------------------------------------------------
    # Brightness
    # --------------------------------------------------------

    if brightness is not None:

        if brightness < 45:

            recommendations.append(
                {
                    "setting": "Exposure",
                    "current": "Image is relatively dark",
                    "recommendation": (
                        "Consider increasing exposure slightly "
                        "if the scene allows it."
                    ),
                    "reason": ("The overall image brightness is low."),
                }
            )

        elif brightness > 210:

            recommendations.append(
                {
                    "setting": "Exposure",
                    "current": "Image is relatively bright",
                    "recommendation": (
                        "Consider reducing exposure slightly "
                        "if important highlights are being lost."
                    ),
                    "reason": ("The overall image brightness is high."),
                }
            )

    # --------------------------------------------------------
    # Shutter Speed
    # --------------------------------------------------------

    if shutter_speed is not None:

        try:

            shutter_text = str(shutter_speed)

            shutter_value = None

            if "/" in shutter_text:

                parts = shutter_text.replace("s", "").split("/")

                if len(parts) == 2:

                    numerator = float(parts[0])

                    denominator = float(parts[1])

                    if denominator != 0:

                        shutter_value = numerator / denominator

            else:

                shutter_value = float(shutter_text.replace("s", ""))

            if shutter_value is not None and shutter_value >= 1:

                recommendations.append(
                    {
                        "setting": "Shutter Speed",
                        "current": str(shutter_speed),
                        "recommendation": (
                            "Use a tripod or increase shutter "
                            "speed if camera movement is visible."
                        ),
                        "reason": (
                            "A relatively slow shutter speed "
                            "can increase the risk of motion blur."
                        ),
                    }
                )

        except (
            ValueError,
            TypeError,
        ):
            pass

    # --------------------------------------------------------
    # Aperture
    # --------------------------------------------------------

    if aperture is not None:

        try:

            aperture_text = str(aperture).replace(
                "f/",
                "",
            )

            aperture_value = float(aperture_text)

            if aperture_value >= 8:

                recommendations.append(
                    {
                        "setting": "Aperture",
                        "current": f"f/{aperture_value:g}",
                        "recommendation": (
                            "If you want more background "
                            "separation, consider using a "
                            "wider aperture."
                        ),
                        "reason": (
                            "A smaller aperture opening generally "
                            "produces greater depth of field."
                        ),
                    }
                )

        except (
            ValueError,
            TypeError,
        ):
            pass

    # --------------------------------------------------------
    # Fallback
    # --------------------------------------------------------

    if not recommendations:

        recommendations.append(
            {
                "setting": "Exposure",
                "current": "No major exposure warning",
                "recommendation": (
                    "The measured exposure evidence does not "
                    "suggest an obvious camera-setting adjustment."
                ),
                "reason": (
                    "The current measurements are within "
                    "the basic evaluation ranges."
                ),
            }
        )

    return recommendations


# ============================================================
# PHOTO SCORING ENGINE
# ============================================================


def calculate_exposure_score(
    shadow_clipping,
    highlight_clipping,
    brightness,
):
    """
    Calculate exposure score from measured image evidence.
    """

    if brightness is None or shadow_clipping is None or highlight_clipping is None:
        return 0

    score = 100

    # --------------------------------------------------------
    # Shadow clipping
    # --------------------------------------------------------

    if shadow_clipping > 20:

        score -= 35

    elif shadow_clipping > 10:

        score -= 20

    elif shadow_clipping > 5:

        score -= 10

    elif shadow_clipping > 2:

        score -= 5

    # --------------------------------------------------------
    # Highlight clipping
    # --------------------------------------------------------

    if highlight_clipping > 20:

        score -= 35

    elif highlight_clipping > 10:

        score -= 20

    elif highlight_clipping > 5:

        score -= 10

    elif highlight_clipping > 2:

        score -= 5

    # --------------------------------------------------------
    # Brightness
    # --------------------------------------------------------

    if brightness < 50:

        score -= 25

    elif brightness < 80:

        score -= 15

    elif brightness > 210:

        score -= 25

    elif brightness > 180:

        score -= 15

    return clamp_score(score)


# ============================================================
# LIGHTING SCORE
# ============================================================


def calculate_lighting_score(
    brightness,
    contrast,
    shadow_clipping,
    highlight_clipping,
):
    """
    Estimate lighting quality from brightness,
    contrast and clipping.
    """

    if (
        brightness is None
        or contrast is None
        or shadow_clipping is None
        or highlight_clipping is None
    ):
        return 0

    score = 70

    # --------------------------------------------------------
    # Brightness
    # --------------------------------------------------------

    if 80 <= brightness <= 180:

        score += 10

    elif brightness < 50 or brightness > 220:

        score -= 20

    # --------------------------------------------------------
    # Contrast
    # --------------------------------------------------------

    if 30 <= contrast <= 100:

        score += 10

    elif contrast < 20:

        score -= 15

    elif contrast > 150:

        score -= 10

    # --------------------------------------------------------
    # Shadows
    # --------------------------------------------------------

    if shadow_clipping < 5:

        score += 5

    elif shadow_clipping > 15:

        score -= 15

    # --------------------------------------------------------
    # Highlights
    # --------------------------------------------------------

    if highlight_clipping < 5:

        score += 5

    elif highlight_clipping > 15:

        score -= 15

    return clamp_score(score)


# ============================================================
# FOCUS SCORE
# ============================================================


def calculate_focus_score(sharpness):
    """
    Estimate apparent edge detail.

    This is a pixel-based sharpness measurement,
    not actual autofocus accuracy.
    """

    if sharpness is None:
        return 0

    if sharpness >= 100:
        return 100

    if sharpness >= 70:
        return 90

    if sharpness >= 50:
        return 80

    if sharpness >= 35:
        return 70

    if sharpness >= 25:
        return 60

    if sharpness >= 15:
        return 45

    if sharpness >= 8:
        return 30

    return 20


# ============================================================
# COMPOSITION SCORE
# ============================================================


def calculate_composition_score(
    aspect_ratio: float,
    brightness: float,
    contrast: float,
    saturation: float,
) -> int:
    """
    Estimate composition quality using measurable image characteristics.

    This is a rule-based composition estimate.
    It does not perform semantic subject or object detection.
    """

    score = 50.0

    # ========================================================
    # 1. ASPECT RATIO
    # ========================================================

    common_ratios = [
        1.0,  # Square
        4 / 3,  # Common digital format
        3 / 2,  # DSLR / APS-C
        16 / 9,  # Landscape / video
        4 / 5,  # Portrait
    ]

    ratio_distance = min(abs(aspect_ratio - ratio) for ratio in common_ratios)

    if ratio_distance < 0.05:
        score += 10
    elif ratio_distance < 0.10:
        score += 5
    else:
        score -= 2

    # ========================================================
    # 2. TONAL BALANCE
    # ========================================================

    if 60 <= brightness <= 200:
        score += 8
    elif 40 <= brightness <= 220:
        score += 3
    else:
        score -= 5

    # ========================================================
    # 3. TONAL SEPARATION
    # ========================================================

    if contrast >= 50:
        score += 8
    elif contrast >= 30:
        score += 5
    elif contrast < 15:
        score -= 5

    # ========================================================
    # 4. COLOR BALANCE
    # ========================================================

    if 80 <= saturation <= 160:
        score += 5
    elif 60 <= saturation <= 190:
        score += 2
    else:
        score -= 3

    # ========================================================
    # 5. EXTREME FRAME SHAPE
    # ========================================================

    if aspect_ratio < 0.5 or aspect_ratio > 2.2:
        score -= 5

    # ========================================================
    # FINAL SCORE
    # ========================================================

    return int(
        max(
            0,
            min(
                100,
                round(score),
            ),
        )
    )


# ============================================================
# OVERALL SCORE
# ============================================================


def calculate_overall_score(scores):
    """
    Calculate overall SHASHIN score.
    """

    composition = scores["Composition"]
    exposure = scores["Exposure"]
    lighting = scores["Lighting"]
    focus = scores["Focus"]

    overall = composition * 0.30 + exposure * 0.30 + lighting * 0.20 + focus * 0.20

    return round(overall)


# ============================================================
# DYNAMIC STRENGTHS
# ============================================================


def generate_strengths(
    exposure_score,
    lighting_score,
    focus_score,
    shadow_clipping,
    highlight_clipping,
    contrast,
    saturation,
):
    strengths = []

    if highlight_clipping < 5:

        strengths.append("Highlight clipping is relatively limited.")

    if shadow_clipping < 5:

        strengths.append("Shadow clipping is relatively limited.")

    if exposure_score >= 80:

        strengths.append("Overall exposure is well controlled.")

    if lighting_score >= 80:

        strengths.append("The image has a balanced tonal range.")

    if focus_score >= 75:

        strengths.append("The image contains strong edge detail.")

    if 30 <= contrast <= 100:

        strengths.append("The image has useful tonal separation.")

    if 30 <= saturation <= 150:

        strengths.append("Color saturation is within a moderate range.")

    if not strengths:

        strengths.append(
            "The photograph contains measurable image "
            "information that can be used for further analysis."
        )

    return strengths[:4]


# ============================================================
# DYNAMIC IMPROVEMENTS
# ============================================================


def generate_improvements(
    exposure_score,
    lighting_score,
    focus_score,
    composition_score,
    shadow_clipping,
    highlight_clipping,
    contrast,
    saturation,
):
    improvements = []

    if focus_score < 60:

        improvements.append(
            "The image has relatively limited edge detail " "and may appear soft."
        )

    if highlight_clipping > 5:

        improvements.append("Some highlight detail may be getting lost.")

    if shadow_clipping > 5:

        improvements.append("Some shadow detail may be getting lost.")

    if contrast < 25:

        improvements.append("The image has relatively low tonal contrast.")

    if contrast > 150:

        improvements.append("The image has very strong tonal contrast.")

    if saturation > 180:

        improvements.append("Color saturation is relatively strong.")

    if saturation < 20:

        improvements.append("Color saturation is relatively low.")

    if composition_score < 60:

        improvements.append(
            "Consider experimenting with subject placement " "and framing."
        )

    if not improvements:

        improvements.append(
            "Try experimenting with perspective, framing, "
            "and light to further develop the photograph."
        )

    return improvements[:4]


# ============================================================
# DYNAMIC PRACTICE CHALLENGE
# ============================================================


def generate_practice_challenge(
    exposure_score,
    focus_score,
    lighting_score,
    composition_score,
):
    """
    Generate a practice exercise based on the weakest area.
    """

    scores = {
        "Exposure": exposure_score,
        "Focus": focus_score,
        "Lighting": lighting_score,
        "Composition": composition_score,
    }

    weakest_area = min(
        scores,
        key=scores.get,
    )

    if weakest_area == "Focus":

        return {
            "title": "Practice sharper photographs.",
            "description": (
                "Photograph the same subject three times while "
                "keeping the camera steady. Compare the edge "
                "detail in each photograph."
            ),
        }

    if weakest_area == "Exposure":

        return {
            "title": "Shoot the same subject at three exposures.",
            "description": (
                "Take three photographs while slightly changing "
                "your exposure. Compare the brightest and darkest "
                "areas in each image."
            ),
        }

    if weakest_area == "Lighting":

        return {
            "title": "Photograph the same subject in different light.",
            "description": (
                "Try the same subject in soft light, side light, "
                "and stronger directional light. Compare how the "
                "tonal range changes."
            ),
        }

    return {
        "title": "Shoot the same subject three ways.",
        "description": (
            "Take three photographs while changing your position, "
            "composition, or framing. Compare the resulting images."
        ),
    }


# ============================================================
# WHY IT MATTERS
# ============================================================


def generate_why_it_matters(
    weakest_area,
):
    """
    Explain why the weakest measured area matters.
    """

    if weakest_area == "Exposure":

        return {
            "title": "Understand your exposure",
            "explanation": (
                "Exposure affects how much detail is preserved "
                "in the darkest and brightest parts of a photograph."
            ),
        }

    if weakest_area == "Lighting":

        return {
            "title": "Understand your light",
            "explanation": (
                "Light controls brightness, contrast, shadows, "
                "and the way your subject is visually separated "
                "from its surroundings."
            ),
        }

    if weakest_area == "Focus":

        return {
            "title": "Understand image sharpness",
            "explanation": (
                "Sharp edge detail helps important parts of a "
                "photograph appear clear and defined."
            ),
        }

    return {
        "title": "Understand your composition",
        "explanation": (
            "Composition affects how the viewer moves through "
            "your photograph and where attention is directed."
        ),
    }


# ============================================================
# MAIN PHOTO INSPECTION
# ============================================================


def inspect_photo(file_path):
    """
    Run the complete SHASHIN photo inspection pipeline.
    """

    # ========================================================
    # FILE INFORMATION
    # ========================================================

    file_size = os.path.getsize(file_path)

    # ========================================================
    # IMAGE INFORMATION
    # ========================================================

    image_info = extract_image_information(file_path)

    aspect_ratio = image_info.get("aspect_ratio")

    # ========================================================
    # EXIF
    # ========================================================

    exif = extract_exif(file_path)

    # ========================================================
    # IMAGE METRICS
    # ========================================================

    metrics = calculate_image_metrics(file_path)

    brightness = metrics.get("brightness")

    contrast = metrics.get("contrast")

    saturation = metrics.get("saturation")

    sharpness = metrics.get("sharpness")

    # ========================================================
    # EXPOSURE METRICS
    # ========================================================

    exposure = calculate_exposure_metrics(file_path)

    shadow_clipping = exposure.get("shadow_clipping")

    highlight_clipping = exposure.get("highlight_clipping")

    midtone_percentage = exposure.get("midtone_percentage")

    # ========================================================
    # INTERPRETATION
    # ========================================================

    interpretation = interpret_photo(
        brightness=brightness,
        shadow_clipping=shadow_clipping,
        highlight_clipping=highlight_clipping,
        contrast=contrast,
        saturation=saturation,
        sharpness=sharpness,
    )

    # ========================================================
    # EVALUATION
    # ========================================================

    evaluation = evaluate_exposure(
        brightness=brightness,
        shadow_clipping=shadow_clipping,
        highlight_clipping=highlight_clipping,
    )

    # ========================================================
    # CAMERA RECOMMENDATIONS
    # ========================================================

    camera_recommendations = recommend_camera_settings(
        iso=exif.get("ISO"),
        aperture=exif.get("Aperture"),
        shutter_speed=exif.get("ShutterSpeed"),
        brightness=brightness,
        shadow_clipping=shadow_clipping,
        highlight_clipping=highlight_clipping,
    )

    # ========================================================
    # PHOTO SCORING
    #
    # IMPORTANT:
    # These calculations MUST be inside inspect_photo()
    # because brightness, contrast, saturation, sharpness,
    # and clipping values are created above.
    # ========================================================

    exposure_score = calculate_exposure_score(
        brightness=brightness,
        shadow_clipping=shadow_clipping,
        highlight_clipping=highlight_clipping,
    )

    lighting_score = calculate_lighting_score(
        brightness=brightness,
        contrast=contrast,
        shadow_clipping=shadow_clipping,
        highlight_clipping=highlight_clipping,
    )

    focus_score = calculate_focus_score(
        sharpness=sharpness,
    )

    composition_score = calculate_composition_score(
        aspect_ratio=aspect_ratio,
        brightness=brightness,
        contrast=contrast,
        saturation=saturation,
    )

    scores = {
        "Composition": composition_score,
        "Exposure": exposure_score,
        "Lighting": lighting_score,
        "Focus": focus_score,
    }

    overall_score = calculate_overall_score(scores)

    # ========================================================
    # DYNAMIC FEEDBACK
    # ========================================================

    strengths = generate_strengths(
        exposure_score=exposure_score,
        lighting_score=lighting_score,
        focus_score=focus_score,
        shadow_clipping=shadow_clipping,
        highlight_clipping=highlight_clipping,
        contrast=contrast,
        saturation=saturation,
    )

    improvements = generate_improvements(
        exposure_score=exposure_score,
        lighting_score=lighting_score,
        focus_score=focus_score,
        composition_score=composition_score,
        shadow_clipping=shadow_clipping,
        highlight_clipping=highlight_clipping,
        contrast=contrast,
        saturation=saturation,
    )

    # ========================================================
    # FIND WEAKEST AREA
    # ========================================================

    weakest_area = min(
        scores,
        key=scores.get,
    )

    # ========================================================
    # WHY IT MATTERS
    # ========================================================

    why_it_matters = generate_why_it_matters(weakest_area)

    # ========================================================
    # PRACTICE CHALLENGE
    # ========================================================

    practice_challenge = generate_practice_challenge(
        exposure_score=exposure_score,
        focus_score=focus_score,
        lighting_score=lighting_score,
        composition_score=composition_score,
    )

    # ========================================================
    # AI COACHING (DECOUPLED)
    # ========================================================
    # Technical inspection must not wait for Gemini. Initial AI
    # coaching will be requested separately in a later API stage.

    ai_coaching = {
        "status": "pending",
        "coaching": None,
        "message": "AI coaching has not been generated yet.",
    }

    # ========================================================
    # FINAL RESPONSE
    # ========================================================

    return {
        "message": "Photo inspected successfully",
        "filename": Path(file_path).name,
        "content_type": None,
        "file_size_bytes": file_size,
        # ----------------------------------------------------
        # IMAGE
        # ----------------------------------------------------
        "image": {
            "format": image_info.get("format"),
            "width": image_info.get("width"),
            "height": image_info.get("height"),
            "aspect_ratio": aspect_ratio,
        },
        # ----------------------------------------------------
        # EXIF
        # ----------------------------------------------------
        "exif": exif,
        # ----------------------------------------------------
        # IMAGE METRICS
        # ----------------------------------------------------
        "metrics": {
            "brightness": brightness,
            "contrast": contrast,
            "saturation": saturation,
            "sharpness": sharpness,
        },
        # ----------------------------------------------------
        # EXPOSURE
        # ----------------------------------------------------
        "exposure": {
            "shadow_clipping": shadow_clipping,
            "highlight_clipping": highlight_clipping,
            "midtone_percentage": midtone_percentage,
        },
        # ----------------------------------------------------
        # INTERPRETATION
        # ----------------------------------------------------
        "interpretation": {
            "observations": interpretation.get(
                "observations",
                [],
            ),
            "possible_issues": interpretation.get(
                "possible_issues",
                [],
            ),
        },
        # ----------------------------------------------------
        # EVALUATION
        # ----------------------------------------------------
        "evaluation": evaluation,
        # ----------------------------------------------------
        # CAMERA RECOMMENDATIONS
        # ----------------------------------------------------
        "camera_recommendations": camera_recommendations,
        # ====================================================
        # SHASHIN ANALYSIS
        # ====================================================
        "analysis": {
            "overallScore": overall_score,
            "scores": [
                {
                    "name": "Composition",
                    "score": composition_score,
                },
                {
                    "name": "Exposure",
                    "score": exposure_score,
                },
                {
                    "name": "Lighting",
                    "score": lighting_score,
                },
                {
                    "name": "Focus",
                    "score": focus_score,
                },
            ],
            "strengths": strengths,
            "improvements": improvements,
            "whyItMatters": why_it_matters,
            "practiceChallenge": practice_challenge,
        },
        # ====================================================
        # AI COACH
        # ====================================================
        "ai_coaching": ai_coaching,
    }


# ============================================================
# SECURE PHOTO UPLOAD HELPERS
# ============================================================

logger = logging.getLogger("shashin.uploads")
_storage_lock = threading.Lock()
_ai_rate_lock = threading.Lock()
_ai_rate_events = defaultdict(deque)

ALLOWED_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".webp", ".nef", ".cr2", ".cr3", ".arw", ".dng", ".tif", ".tiff"
}
RAWW_EXTENSIONS = {".nef", ".cr2", ".cr3", ".arw", ".dng"}
RASTER_FORMATS = {
    ".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP", ".tif": "TIFF", ".tiff": "TIFF"
}


def enforce_ai_rate_limit(user_key: str, client_ip: str) -> None:
    now = time.monotonic()
    window = get_ai_rate_limit_window_seconds()
    key = f"{user_key}:{client_ip}"
    with _ai_rate_lock:
        events = _ai_rate_events[key]
        while events and now - events[0] >= window:
            events.popleft()
        if len(events) >= get_ai_rate_limit_requests():
            raise HTTPException(status_code=429, detail="Too many AI requests. Please try again shortly.")
        events.append(now)


def _stored_upload_bytes() -> int:
    """One-time directory scan used to initialize the process storage counter."""
    total = 0
    for item in UPLOAD_DIR.rglob("*"):
        try:
            if item.is_file():
                total += item.stat().st_size
        except OSError:
            continue
    return total


_storage_used_bytes = None


def _release_storage_bytes(amount: int) -> None:
    global _storage_used_bytes
    if amount <= 0:
        return
    with _storage_lock:
        if _storage_used_bytes is not None:
            _storage_used_bytes = max(0, _storage_used_bytes - amount)


async def _save_upload_bounded(file: UploadFile, destination: Path) -> int:
    """Write bounded chunks while atomically reserving storage in memory."""
    global _storage_used_bytes
    max_size = get_max_upload_size_bytes()
    total = 0
    reserved = 0
    try:
        with destination.open("xb") as output:
            while True:
                chunk = await file.read(64 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_size:
                    raise HTTPException(status_code=413, detail="Photo exceeds the maximum upload size.")

                with _storage_lock:
                    if _storage_used_bytes is None:
                        _storage_used_bytes = _stored_upload_bytes()
                    if _storage_used_bytes + len(chunk) > get_max_storage_bytes():
                        raise HTTPException(status_code=507, detail="SHASHIN photo storage capacity has been reached.")
                    # Reserve before writing: competing threads see this amount.
                    _storage_used_bytes += len(chunk)
                    reserved += len(chunk)

                output.write(chunk)

        if total == 0:
            raise HTTPException(status_code=400, detail="The uploaded file is empty.")
        # Keep the reservation on success; it now represents the retained file.
        return total
    except Exception:
        # Remove partial bytes before releasing their reservation. If unlink
        # fails, retain the reservation so the storage cap remains conservative.
        try:
            destination.unlink(missing_ok=True)
        except OSError:
            pass
        else:
            _release_storage_bytes(reserved)
        raise


def _validate_raster_image(path: Path, extension: str) -> tuple[int, int, str]:
    expected_format = RASTER_FORMATS.get(extension)
    if not expected_format:
        raise HTTPException(status_code=415, detail="This image format is not supported.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as image:
                actual_format = image.format
                width, height = image.size
                if actual_format != expected_format:
                    raise HTTPException(status_code=415, detail="The file content does not match its image extension.")
                if width < 1 or height < 1 or width * height > get_max_image_pixels():
                    raise HTTPException(status_code=413, detail="Image dimensions exceed the supported limit.")
                image.verify()
            with Image.open(path) as decoded:
                decoded.load()
        return width, height, actual_format
    except HTTPException:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(status_code=413, detail="Image dimensions exceed the supported limit.")
    except Exception:
        raise HTTPException(status_code=415, detail="The uploaded file is not a valid supported image.")


def _create_raw_preview(path: Path, extension: str) -> tuple[Path, int, int]:
    """Decode supported camera RAW files to a temporary analysis preview."""
    if extension not in RAWW_EXTENSIONS:
        raise HTTPException(status_code=415, detail="This RAW format is not supported.")
    try:
        import rawpy
        with rawpy.imread(str(path)) as raw:
            width = int(raw.sizes.width)
            height = int(raw.sizes.height)
            if width < 1 or height < 1 or width * height > get_max_image_pixels():
                raise HTTPException(status_code=413, detail="RAW image dimensions exceed the supported limit.")
            rgb = raw.postprocess(use_camera_wb=True, output_bps=8)
            height, width = rgb.shape[:2]
        fd, preview_name = tempfile.mkstemp(prefix="shashin_raw_", suffix=".jpg")
        os.close(fd)
        preview_path = Path(preview_name)
        try:
            Image.fromarray(rgb).save(preview_path, format="JPEG", quality=94)
            return preview_path, width, height
        except Exception:
            preview_path.unlink(missing_ok=True)
            raise
    except HTTPException:
        raise
    except ImportError:
        raise HTTPException(status_code=503, detail="RAW photo decoding is unavailable on this server. Please contact support.")
    except Exception:
        raise HTTPException(status_code=415, detail="SHASHIN could not decode this RAW file. The file may be unsupported or damaged.")


async def process_photo_upload(file: UploadFile) -> dict:
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename was provided.")
    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Unsupported image format.")

    safe_filename = f"{uuid.uuid4().hex}{extension}"
    file_path = UPLOAD_DIR / safe_filename
    preview_path = None
    succeeded = False
    original_size = 0

    try:
        original_size = await _save_upload_bounded(file, file_path)
        if extension in RAWW_EXTENSIONS:
            preview_path, raw_width, raw_height = _create_raw_preview(file_path, extension)
            result = await run_in_threadpool(inspect_photo, preview_path)
            result["exif"] = await run_in_threadpool(extract_exif, file_path)
            result["image"]["format"] = extension.lstrip(".").upper()
            result["image"]["width"] = raw_width
            result["image"]["height"] = raw_height
            result["image"]["aspect_ratio"] = round(raw_width / raw_height, 4)
        else:
            _validate_raster_image(file_path, extension)
            result = await run_in_threadpool(inspect_photo, file_path)

        result["filename"] = file.filename
        result["content_type"] = file.content_type or "application/octet-stream"
        result["file_size_bytes"] = original_size
        succeeded = True
        return result
    except HTTPException:
        raise
    except Exception as error:
        logger.error("Photo processing failed for upload id %s (error_type=%s).", safe_filename, type(error).__name__)
        raise HTTPException(status_code=500, detail="Photo processing failed. Please try another image.")
    finally:
        if preview_path is not None:
            try:
                preview_path.unlink(missing_ok=True)
            except OSError:
                logger.warning("Unable to remove temporary RAW preview for upload id %s.", safe_filename)
        if not succeeded:
            try:
                file_path.unlink(missing_ok=True)
            except OSError:
                # Keep the reservation if cleanup failed: the bytes may still
                # occupy persistent storage and must continue counting toward cap.
                logger.error("Unable to remove incomplete upload %s.", safe_filename)
            else:
                _release_storage_bytes(original_size)
        await file.close()


# ============================================================
# PHOTO UPLOAD ENDPOINT
# ============================================================


@app.post("/api/v1/photos/upload")
async def upload_photo(
    file: UploadFile = File(...),
    current_user: dict = Depends(require_authenticated_csrf),
):
    """Upload and analyze a photograph; successful originals remain on disk."""
    return await process_photo_upload(file)


@app.post("/api/v1/photos/inspect")
async def inspect_uploaded_photo(
    file: UploadFile = File(...),
    current_user: dict = Depends(require_authenticated_csrf),
):
    """Inspect a photograph while retaining its successful original upload."""
    return await process_photo_upload(file)


# ============================================================
# STARTUP MESSAGE
# ============================================================


async def startup_event():

    print("============================================")

    print("          SHASHIN API STARTED")

    print("============================================")

    print(f"Upload directory: {UPLOAD_DIR}")

    print("EXIF engine: ExifRead")

    print("RAW decoding: rawpy / LibRaw (camera and format dependent)")

    print("Photo scoring: ENABLED")

    print("Dynamic feedback: ENABLED")

    print("============================================")
