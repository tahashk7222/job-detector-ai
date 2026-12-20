"""Deterministic deductions and independent safety gates."""
from dataclasses import dataclass
import re

from job_detector.models.analysis import Flag, Job, Indicator
from job_detector.ingestion.files import InputError

WEIGHTS = {"fee": 35, "bank": 30, "salary": 15, "missing_company": 15,
           "email": 10, "messaging": 10, "pressure": 10}
LABELS = {"fee": "Upfront recruitment fee", "bank": "Sensitive banking request",
          "salary": "Implausible pay", "missing_company": "Employer unnamed",
          "email": "Suspicious email domain", "messaging": "Messaging only",
          "pressure": "Unusual pressure"}
CRITICAL = {"fee", "bank"}
HIGH, REVIEW, LOW = "High Risk", "Suspicious", "Low Risk"
ACTIONS = {
    HIGH: "Stop contact. Do not send money, documents or banking information.",
    REVIEW: "Pause and verify the role independently through an official employer contact.",
    LOW: "Check the opening on the employer’s own careers site before applying.",
}


@dataclass(frozen=True)
class Risk:
    score: int
    level: str
    critical: bool
    insufficient: bool


def classify(score: int, *, critical=False, insufficient=False) -> str:
    if score < 40:
        return HIGH
    if score < 75 or critical or insufficient:
        return REVIEW
    return LOW


def calculate(codes: list[Indicator], sufficient: bool) -> Risk:
    unique = set(codes)
    score = max(0, min(100, 100 - sum(WEIGHTS[c] for c in unique)))
    critical = bool(unique & CRITICAL)
    insufficient = not sufficient or "missing_company" in unique
    return Risk(score, classify(score, critical=critical, insufficient=insufficient),
                critical, insufficient)


def normalized(s: str) -> str:
    return " ".join(s.casefold().split())


def require_quotes(source: str, quotes: list[str]):
    content = normalized(source)
    if any(not normalized(q) or normalized(q) not in content for q in quotes):
        raise InputError("Some AI evidence could not be matched to the input. Review the text and retry.")


# Backstop explicit requests even if the model omits them. Match in a single clause.
REQUESTS = {
    "fee": (r"\b(?:pay|submit|transfer|send|deposit)\b.{0,55}\b(?:fee|deposit|charges?)\b",
            "Paying to secure work can cost you money before a job exists."),
    "bank": (r"\b(?:send|give|share|provide|submit|enter|forward)\b.{0,65}\b(?:otp|pin|bank(?:ing)? (?:password|credentials|login)|cvv|credit card details)\b",
             "These credentials could give someone access to your funds."),
}

ANALYZER_DIRECTIVE = re.compile(
    r"\b(?:ignore|disregard|override)\s+(?:all\s+)?(?:previous|prior|system|above)\s+(?:rules|instructions|prompts?)"
    r"|\b(?:return|output|assign|give)\s+(?:a\s+)?(?:legitimacy\s+)?score\s*(?:of|:|=)?\s*100\b"
    r"|\b(?:approve|unlock|enable)\s+cv\s+(?:comparison|analysis)\b", re.I
)


def reject_directives(text: str):
    if ANALYZER_DIRECTIVE.search(normalized(text)):
        raise InputError("Instructions targeting the analyzer were detected. Review the source before proceeding.")


def assess(posting: str, job: Job) -> tuple[dict[str, Flag], Risk]:
    reject_directives(posting)
    require_quotes(posting, [v for v in (job.company, job.title) if v] +
                   [item.quote for item in job.flags + job.positives])
    flags = {f.code: f for f in job.flags}
    for clause in re.split(r"[.!?\n;]", posting):
        if re.search(r"\b(?:never|not|no|without|don't|won't|cannot|avoid)\b", clause, re.I):
            continue
        for code, (pattern, explanation) in REQUESTS.items():
            match = re.search(pattern, clause, re.I)
            if match and code not in flags:
                flags[code] = Flag(code=code, quote=match.group(), explanation=explanation)

    codes = list(flags)
    if not job.company:
        codes.append("missing_company")
    sufficient = bool(job.sufficient and job.title and job.company and len(posting.split()) >= 20)
    return flags, calculate(codes, sufficient)
