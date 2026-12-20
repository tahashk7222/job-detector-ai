"""Application operations. Only the current assessed posting can authorize CV work."""
from dataclasses import dataclass
from hashlib import sha256

from job_detector.ingestion.files import CV_LIMIT, JOB_LIMIT, InputError, clean, pdf_text, screenshot
from job_detector.models.analysis import Compatibility, Flag, Job, Transcript
from job_detector.rag.retrieve import Reference, retrieve
from job_detector.services import prompts
from job_detector.services.gemini import generate
from job_detector.workflows.risk import LOW, Risk, assess, reject_directives, require_quotes


@dataclass(frozen=True)
class Source:
    text: str = ""
    name: str = ""
    data: bytes = b""

    @property
    def fingerprint(self) -> str:
        h = sha256()
        for part in (self.text.encode(), self.name.encode(), self.data):
            h.update(len(part).to_bytes(8))
            h.update(part)
        return h.hexdigest()


@dataclass(frozen=True)
class Report:
    fingerprint: str
    posting: str
    job: Job
    flags: dict[str, Flag]
    risk: Risk
    references: tuple[Reference, ...]


def eligible(report: Report | None, current: Source) -> bool:
    if not report or report.fingerprint != current.fingerprint:
        return False
    _, risk = assess(report.posting, report.job)
    return risk == report.risk and risk.level == LOW and not risk.critical and not risk.insufficient


def analyze_job(source: Source, consent_for: str | None, key: str) -> Report:
    if consent_for != source.fingerprint:
        raise InputError("Consent is required for this posting.")
    if source.name:
        image = screenshot(source.name, source.data)
        transcript = generate(key, prompts.OCR, Transcript, {}, image)
        posting = clean(transcript.text, JOB_LIMIT)
    else:
        posting = clean(source.text, JOB_LIMIT)
    reject_directives(posting)
    references = retrieve(posting)
    payload = {"posting": posting, "references": [
        {"id": d.id, "guidance": d.text} for d in references
    ]}
    job = generate(key, prompts.JOB, Job, payload)
    flags, risk = assess(posting, job)
    return Report(source.fingerprint, posting, job, flags, risk, references)


def compare_cv(report: Report | None, current: Source, cv: Source,
               consent_for: tuple[str, str] | None, key: str) -> Compatibility:
    if not eligible(report, current):
        raise InputError("CV analysis requires a current Low Risk assessment.")
    if consent_for != (current.fingerprint, cv.fingerprint):
        raise InputError("Consent is required for this job and CV.")
    text = pdf_text(cv.name, cv.data) if cv.name else clean(cv.text, CV_LIMIT)
    reject_directives(text)
    result = generate(key, prompts.CV, Compatibility, {"posting": report.posting, "cv": text})
    require_quotes(text, [m.cv_quote for m in result.matches] + result.experience_quotes)
    return result
