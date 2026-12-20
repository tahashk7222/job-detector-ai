"""Opt-in live developer check with synthetic content only. Never log payloads."""
import logging
from pathlib import Path
import tomllib

from job_detector.samples import CV, JOBS
from job_detector.config import GEMINI_MODEL
from job_detector.services.gemini import GeminiCheckError
from job_detector.ingestion.files import InputError
from job_detector.workflows.analyze import Source, analyze_job, compare_cv, eligible


def main():
    logging.disable(logging.CRITICAL)
    try:
        with (Path(__file__).resolve().parents[1] / ".streamlit" / "secrets.toml").open("rb") as f:
            key = tomllib.load(f).get("GEMINI_API_KEY")
        source = Source(text=JOBS["Low-risk software internship"])
        cv = Source(text=CV)
        report = analyze_job(source, source.fingerprint, key)
        print(GEMINI_MODEL, "job response validated", report.risk.level,
              report.risk.score, "references", len(report.references), flush=True)
        if not eligible(report, source):
            print("CV blocked by the risk assessment.")
            return 1
        compare_cv(report, source, cv, (source.fingerprint, cv.fingerprint), key)
        print("CV response and evidence validated.")
        return 0
    except (GeminiCheckError, InputError) as exc:
        print(str(exc))
    except Exception as exc:
        print("Check failed:", type(exc).__name__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
