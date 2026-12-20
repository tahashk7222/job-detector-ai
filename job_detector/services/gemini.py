"""Small typed Gemini boundary shared by the app and synthetic probe."""

from contextlib import contextmanager
from io import BytesIO
import json
import logging

from google import genai
from google.genai import errors, types
from PIL import Image
from pydantic import BaseModel, ValidationError

from job_detector.config import API_TIMEOUT_MS, GEMINI_MODEL
from job_detector.models.health import ConnectivityResponse

logging.getLogger("google_genai").setLevel(logging.ERROR)
logging.getLogger("httpx").setLevel(logging.WARNING)


class GeminiCheckError(RuntimeError):
    """A safe diagnostic that never includes provider bodies or credentials."""


@contextmanager
def connection(api_key: str):
    if not isinstance(api_key, str) or not api_key.strip():
        raise GeminiCheckError("GEMINI_API_KEY is missing or empty.")
    try:
        options = types.HttpOptions(
            timeout=API_TIMEOUT_MS, retry_options=types.HttpRetryOptions(attempts=1)
        )
        with genai.Client(api_key=api_key, http_options=options) as client:
            yield client
    except GeminiCheckError:
        raise
    except errors.APIError as exc:
        messages = {
            400: "Gemini rejected the request. Check model compatibility and input.",
            401: "Gemini authentication failed. Check the key privately.",
            403: "Gemini access denied. Check API access privately.",
            404: "The configured Gemini model was not found.",
            429: "Gemini quota or rate limit reached. Retry later or review quota privately.",
        }
        raise GeminiCheckError(
            messages.get(exc.code, "Gemini service error. Retry later.")
            + (f" (HTTP {exc.code})" if isinstance(exc.code, int) else "")
        ) from None
    except ValidationError:
        raise GeminiCheckError("Invalid structured response. Check your input and retry.") from None
    except Exception:
        raise GeminiCheckError("Gemini connection failed. Check network access and retry.") from None


def generate[T: BaseModel](api_key: str, system: str, schema: type[T],
                           payload: dict, image: bytes | None = None) -> T:
    parts = [json.dumps(payload, ensure_ascii=False)]
    if image is not None:
        parts.append(types.Part.from_bytes(data=image, mime_type="image/jpeg"))
    with connection(api_key) as client:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=parts,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                response_json_schema=schema.model_json_schema(),
                max_output_tokens=5000,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            ),
        )
        return schema.model_validate_json(response.text or "")


def check_connectivity(api_key: str, model: str = GEMINI_MODEL) -> ConnectivityResponse:
    """Send only a generated blue square and fixed text, never user content.

    Images are inline bytes, not Files API uploads. Raw errors and generated
    responses must not be logged. This function is called only by the CLI probe.
    """
    with connection(api_key) as client:
        available = client.models.list()
        if not any(
            item.name == f"models/{model}"
            and "generateContent" in (item.supported_actions or [])
            for item in available
        ):
            raise GeminiCheckError("The configured model is unavailable to this key.")

        with BytesIO() as buffer:
            with Image.new("RGB", (64, 64), color="blue") as image:
                image.save(buffer, format="PNG")
            image_bytes = buffer.getvalue()

        response = client.models.generate_content(
            model=model,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type="image/png"),
                "Identify the dominant color of the attached square. "
                "Return JSON with status set to ready and image_color set "
                "to the lowercase English name of the color.",
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_json_schema=ConnectivityResponse.model_json_schema(),
                max_output_tokens=512,
                temperature=0,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(
                    disable=True
                ),
            ),
        )
        return ConnectivityResponse.model_validate_json(response.text or "")
