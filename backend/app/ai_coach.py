import json
import os
import time
import logging

from dotenv import load_dotenv
from google import genai
from google.genai import types


load_dotenv()

logger = logging.getLogger("shashin.ai")

api_key = os.getenv("GEMINI_API_KEY")

client = genai.Client(api_key=api_key) if api_key else None

# Ask SHASHIN uses an isolated client so its timeout/retry policy cannot
# change generate_ai_coaching() or the existing photo-coaching pipeline.
ASK_TRANSPORT_TIMEOUT_MILLISECONDS = 15_000
ASK_MODEL = "gemini-3.5-flash-lite"

ask_client = (
    genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=ASK_TRANSPORT_TIMEOUT_MILLISECONDS,
            retry_options=types.HttpRetryOptions(attempts=0),
        ),
    )
    if api_key
    else None
)


# ============================================================
# CONFIGURATION
# ============================================================

PRIMARY_MODEL = "gemini-3.8-flash"
FALLBACK_MODEL = "gemini-3.5-flash-lite"

MAX_RETRIES = 2
RETRY_DELAY = 1.5


# ============================================================
# HELPER
# ============================================================


def is_temporary_error(error: Exception) -> bool:
    """
    Detect temporary Gemini/API availability errors.
    """

    error_text = str(error).lower()

    temporary_errors = [
        "503",
        "service_unavailable",
        "currently experiencing high demand",
        "temporarily unavailable",
        "overloaded",
        "deadline exceeded",
        "timeout",
    ]

    return any(message in error_text for message in temporary_errors)


# ============================================================
# AI COACHING
# ============================================================


def generate_ai_coaching(analysis_data: dict) -> dict:
    """
    Generate personalized photography coaching
    from SHASHIN's measured photography analysis.
    """

    if client is None:
        return {
            "status": "unavailable",
            "message": "Gemini API key is not configured.",
        }

    # ========================================================
    # PROMPT
    # ========================================================

    prompt = f"""
You are SHASHIN, an AI photography coach.

You are helping a photographer learn from their own photograph.

Here is measured information from SHASHIN's photography analysis:

{json.dumps(analysis_data, indent=2)}

Use these measurements and camera settings as evidence.

Your job is to explain the photograph in simple, practical photography language.

Provide:

1. A short overall assessment.
2. What the photographer did well.
3. What the photographer should improve.
4. Why the most important issue matters.
5. Specific camera or shooting advice.
6. One practical photography exercise.
7. Teach one important photography concept from this photograph.

Important rules:

- Use the provided measurements as the primary evidence.
- Never invent EXIF values, image properties, or camera behavior.
- Never contradict the measured scores or metrics.
- Do not treat a low sharpness score as proof of incorrect autofocus.
- Treat sharpness as an apparent edge-detail measurement only.
- Low sharpness may result from motion blur, subject movement,
  camera movement, focus accuracy, lens characteristics,
  image processing, compression, or other factors.
- If the available measurements cannot determine the cause,
  explicitly say that the cause cannot be determined from this photo alone.
- Do not claim that a specific lens is soft at a particular aperture
  unless the provided data supports that conclusion.
- Do not claim that a particular camera setting caused an image problem
  unless the measured evidence supports that relationship.
- When recommending a setting change, explain it as a possible experiment,
  not as a guaranteed solution.
- Prefer controlled comparisons when the cause of a problem is uncertain.
- Camera advice must be relevant to the actual EXIF settings provided.
- Do not recommend changing a setting that is already appropriate
  unless there is a clear reason based on the measurements.
- Distinguish between what SHASHIN measured and what is only a possible explanation.
- Do not overstate image quality using words such as "exceptional",
  "remarkably", or "excellent" unless the measured scores clearly justify it.
- Keep advice practical and understandable for a photographer.
- Be specific rather than generic.
- Keep the response concise.
- The lesson must be based on something actually present in this photograph.
- Use the provided EXIF and measured metrics when explaining the lesson.
- Do not invent camera settings.
- Do not repeat the entire AI coaching section.
- Teach one concept deeply but briefly.
- Connect the concept directly to the photographer's current photograph.
- If the available data cannot prove a cause, clearly state that it is uncertain.
- `your_settings` must contain only settings actually present in the provided EXIF.
- Return ONLY valid JSON.

Evidence hierarchy:

1. Measured image metrics
2. EXIF camera settings
3. SHASHIN's calculated scores
4. Reasonable photographic explanations
5. Practical experiments to test uncertain explanations

If the evidence is insufficient to determine something,
do not present an assumption as a fact.


{{
  "summary": "Short overall assessment",

  "what_went_well": [
    "Specific strength",
    "Specific strength"
  ],

  "what_to_improve": [
    "Specific improvement",
    "Specific improvement"
  ],

  "why_it_matters": {{
    "title": "Short title",
    "explanation": "Explain why the main issue matters."
  }},

  "camera_advice": [
    {{
      "setting": "ISO / Aperture / Shutter Speed / Focus / Exposure / Technique",
      "recommendation": "Specific advice",
      "reason": "Why this could help"
    }}
  ],

  "learning": {{
  "title": "Short lesson title",
  "topic": "Photography concept being taught",
  "explanation": "Explain the concept using this photograph and its measured data.",
  "your_settings": [
    {{
      "label": "Setting",
      "value": "Actual value from the provided EXIF"
    }}
  ],
  "what_to_try": "A simple experiment the photographer can perform to understand this concept."
}},

  "practice_challenge": {{
    "title": "Short challenge title",
    "description": "A practical exercise the photographer can perform."
  }}
}}
"""

    # ========================================================
    # MODEL ATTEMPT
    # ========================================================

    models_to_try = [
        PRIMARY_MODEL,
        FALLBACK_MODEL,
    ]

    last_error = None

    for model in models_to_try:

        for attempt in range(MAX_RETRIES + 1):

            try:
                print(
                    f"AI COACHING: trying {model} "
                    f"(attempt {attempt + 1}/{MAX_RETRIES + 1})"
                )

                interaction = client.interactions.create(
                    model=model,
                    input=prompt,
                )

                raw_text = interaction.output_text.strip()

                # ------------------------------------------------
                # Remove accidental markdown JSON fences
                # ------------------------------------------------

                if raw_text.startswith("```"):
                    raw_text = raw_text.replace("```json", "")
                    raw_text = raw_text.replace("```", "")
                    raw_text = raw_text.strip()

                # ------------------------------------------------
                # Parse JSON
                # ------------------------------------------------

                coaching = json.loads(raw_text)

                print(f"AI COACHING: success using {model}")

                return {
                    "status": "success",
                    "coaching": coaching,
                }

            except json.JSONDecodeError as error:

                logger.warning("Gemini coaching returned invalid JSON (%s).", type(error).__name__)

                return {
                    "status": "error",
                    "message": "AI returned an unexpected response format.",
                }

            except Exception as error:

                last_error = error

                logger.warning(
                    "Gemini coaching attempt failed (model=%s, attempt=%s, error_type=%s).",
                    model,
                    attempt + 1,
                    type(error).__name__,
                )

                # ------------------------------------------------
                # Temporary error â†’ retry
                # ------------------------------------------------

                if is_temporary_error(error):

                    if attempt < MAX_RETRIES:

                        print(
                            f"Temporary Gemini error. "
                            f"Retrying in {RETRY_DELAY} seconds..."
                        )

                        time.sleep(RETRY_DELAY)

                        continue

                    # Finished retries for this model.
                    print(f"{model} unavailable after retries.")

                    break

                # ------------------------------------------------
                # Non-temporary error
                # ------------------------------------------------

                print(
                    "Non-temporary Gemini error. " "Trying fallback model if available."
                )

                break

    # ============================================================
    # ALL MODELS FAILED
    # ============================================================

    logger.error("Gemini coaching failed after configured model attempts (%s).", type(last_error).__name__ if last_error else "unknown")

    return {
        "status": "error",
        "message": "AI coaching is temporarily unavailable.",
    }


# ============================================================
# ASK SHASHIN - PHOTO QUESTION ANSWERING
# ============================================================


def answer_photo_question(question: str, analysis_data: dict) -> dict:
    """Answer a photographer's question using the current photo analysis."""

    request_started = time.perf_counter()
    print("ASK SHASHIN: request started")

    def finish(result: dict) -> dict:
        total_seconds = time.perf_counter() - request_started
        print(f"ASK SHASHIN: total response time {total_seconds:.2f}s")
        return result

    if ask_client is None:
        print("ASK SHASHIN: unavailable - Gemini API key is not configured")
        return finish({
            "status": "error",
            "error_code": "configuration_error",
            "message": "SHASHIN's AI service is not configured. Please try again later.",
        })

    prompt = f"""
You are SHASHIN, a patient, accurate and practical photography coach.
Answer the photographer's exact question about their currently analyzed photograph.

PHOTO ANALYSIS DATA (authoritative source for photo-specific facts):
{json.dumps(analysis_data, indent=2)}

PHOTOGRAPHER'S QUESTION:
{question}

EVIDENCE AND ACCURACY RULES:
- Treat the supplied analysis_data as the authoritative source for all provided photo facts.
- Preserve every numerical value exactly as supplied, including decimal precision and percentages.
  Never estimate, round, recalculate, reinterpret or substitute a supplied value.
- In particular, never confuse shadow clipping with highlight clipping or change their values.
- Separate measured facts, SHASHIN's interpretations, possible explanations and recommendations.
- Do not claim to have visually inspected the photograph. This request supplies analysis data,
  not the image itself.
- Do not invent or assert background blur/bokeh, subject appearance, composition, framing,
  focus placement, lighting direction, scene details, subject movement or frozen action.
- If visual evidence is unavailable, explain only what the supplied measurements and EXIF suggest.
- Never assume a lens's maximum aperture unless the supplied lens information establishes it.
- Do not assume the subject was moving or that the shutter speed froze action.
- Shutter-speed guidance must account for the unknowns: subject movement, focal length,
  camera stability and image stabilization. State uncertainty where relevant.
- Distinguish measured apparent sharpness from focus accuracy, camera movement,
  subject movement, optical characteristics, atmospheric distortion and digital noise.
- A low sharpness measurement or score does not prove autofocus failure.
- Higher ISO can increase visible noise. Lowering ISO does not directly fix missed focus
  or motion blur; explain exposure trade-offs before recommending an ISO change.
- Explain aperture accurately: it affects light entering the camera and depth of field.
  Do not claim a specific background blur effect without visual evidence and sufficient context.
- Explain that stopping down (using a higher f-number) reduces incoming light and may require
  a slower shutter speed or higher ISO to maintain exposure.
- Interpret brightness, contrast, shadow clipping, highlight clipping and midtone percentage
  as separate measurements. Do not equate overall exposure with localized clipping.
- If the evidence cannot establish a cause, say so plainly and suggest a simple controlled test.
- Use cautious wording such as "the measurements suggest", "one possible explanation",
  "the available data cannot confirm", or "you can test this by" when appropriate.
- Make recommendations relevant to the actual EXIF and measurements provided.
- Do not recommend changing a setting that is already appropriate without a clear reason.
- Answer the question directly, explain technical terms briefly and give practical next steps.
- Do not repeat the full photo analysis. Normally use 2-5 concise paragraphs or a short list.
- Return plain text only. Do not return JSON, markdown code fences or invented facts.
"""

    model_started = time.perf_counter()
    print(f"ASK SHASHIN: primary call started ({ASK_MODEL})")

    try:
        response = ask_client.models.generate_content(
            model=ASK_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                thinking_config=types.ThinkingConfig(thinking_level="LOW"),
            ),
        )

        answer = (response.text or "").strip()
        if not answer:
            print("ASK SHASHIN: provider returned an empty answer")
            return finish({
                "status": "error",
                "error_code": "empty_response",
                "message": "SHASHIN received an incomplete response. Please try again.",
            })

        print(
            f"ASK SHASHIN: primary completed in "
            f"{time.perf_counter() - model_started:.2f}s"
        )
        print(f"ASK SHASHIN: success using {ASK_MODEL}")
        return finish({
            "status": "success",
            "answer": answer,
        })

    except Exception as error:
        elapsed = time.perf_counter() - model_started
        status_code = (
            getattr(error, "code", None)
            or getattr(error, "status_code", None)
        )
        error_name = type(error).__name__
        error_text = str(error).lower()

        logger.warning(
            "Ask SHASHIN provider request failed after %.2fs (error_type=%s, status=%s).",
            elapsed,
            error_name,
            status_code,
        )

        if status_code in (401, 403) or "unauthorized" in error_text or "forbidden" in error_text:
            error_code = "authentication_error"
            message = "SHASHIN could not authenticate with its AI service. Please check the backend configuration."
        elif status_code == 429 or "429" in error_text or "resource_exhausted" in error_text or "quota" in error_text:
            error_code = "rate_limited"
            message = "SHASHIN's AI service is receiving too many requests. Please try again shortly."
        elif status_code in (408, 504) or "timeout" in error_name.lower() or "timed out" in error_text:
            error_code = "timeout"
            message = "SHASHIN's response timed out. Please try again."
        elif (isinstance(status_code, int) and status_code >= 500) or any(
            marker in error_text for marker in ("503", "500", "service unavailable", "overloaded")
        ):
            error_code = "provider_unavailable"
            message = "SHASHIN's AI service is temporarily unavailable. Please try again shortly."
        elif "api key" in error_text or "authentication" in error_text:
            error_code = "authentication_error"
            message = "SHASHIN could not authenticate with its AI service. Please check the backend configuration."
        else:
            error_code = "provider_error"
            message = "SHASHIN could not generate an answer right now. Please try again."

        return finish({
            "status": "error",
            "error_code": error_code,
            "message": message,
        })
