"""Run with .venv\\Scripts\\python.exe -m scripts.check_gemini.

Uses the existing local key in memory. Sends only synthetic text and an image.
Never prints secrets, raw exceptions, model output, or provider response bodies.
"""

import argparse
import logging
from pathlib import Path
import tomllib

from job_detector.config import GEMINI_MODEL
from job_detector.services.gemini import GeminiCheckError, check_connectivity


def main() -> int:
    parser = argparse.ArgumentParser(description="Test Gemini using only synthetic text and image content.")
    parser.add_argument("--model", default=GEMINI_MODEL, help="Explicit model to test; no automatic fallback.")
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    secret_path = Path(__file__).resolve().parents[1] / ".streamlit" / "secrets.toml"
    try:
        with secret_path.open("rb") as handle:
            api_key = tomllib.load(handle).get("GEMINI_API_KEY")
    except (OSError, tomllib.TOMLDecodeError):
        print("FAIL: Local Gemini secrets configuration is missing or invalid.")
        return 1

    try:
        check_connectivity(api_key, model=args.model)
    except GeminiCheckError as exc:
        print(f"FAIL: {exc}")
        return 1

    print(f"PASS: {args.model} is accessible; text + inline PNG input and validated JSON output succeeded.")
    print("Only synthetic content was sent. No credentials or generated content were logged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
