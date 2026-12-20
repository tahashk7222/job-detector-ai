"""One session per application journey. Input edits revoke prior consent."""
from base64 import b64encode
from pathlib import Path

import streamlit as st

from job_detector.config import APP_NAME, TAGLINE
from job_detector.ingestion.files import CV_LIMIT, JOB_LIMIT, InputError
from job_detector.samples import CV, JOBS
from job_detector.services.gemini import GeminiCheckError
from job_detector.ui.results import cv_results, job_results
from job_detector.workflows.analyze import Source, analyze_job, compare_cv, eligible


def reset_cv():
    state = st.session_state
    state.pop("comparison", None)
    state.cv_consent = False


def reset_job():
    state = st.session_state
    state.pop("report", None)
    state.job_consent = False
    reset_cv()
    state.pop("cv_text", None)
    state.pop("cv_mode", None)
    state.cv_version = state.get("cv_version", 0) + 1


def sample_job(label):
    reset_job()
    st.session_state.job_mode = "Paste text"
    st.session_state.job_text = JOBS.get(label, "")
    st.session_state.job_version = st.session_state.get("job_version", 0) + 1


def sample_cv():
    reset_cv()
    st.session_state.cv_mode = "Paste text"
    st.session_state.cv_text = CV


def credential():
    try:
        return st.secrets["GEMINI_API_KEY"]
    except Exception:
        raise InputError("Gemini is not configured. Ask the app owner to check the secret.") from None


def source_input(job):
    prefix = "job" if job else "cv"
    reset = reset_job if job else reset_cv
    mode = st.radio("Input method" if job else "CV format",
                    ["Paste text", "Upload screenshot" if job else "Upload PDF"],
                    format_func=lambda label: (":material/notes: " if label == "Paste text"
                                               else ":material/upload_file: ") + label,
                    horizontal=True, label_visibility="collapsed", key=prefix + "_mode", on_change=reset)
    if mode == "Paste text":
        text = st.text_area(
            "Job description" if job else "CV text", key=prefix + "_text", height=180,
            max_chars=JOB_LIMIT if job else CV_LIMIT, on_change=reset,
            placeholder=("Paste the full posting, including the employer, duties and how to apply…"
                         if job else "Include your skills, education, projects and experience…"),
        )
        return Source(text=text)
    version = st.session_state.get(prefix + "_version", 0)
    upload = st.file_uploader(
        "Job screenshot · PNG or JPEG · Up to 12 megapixels" if job else "CV with selectable text · PDF · Up to 8 pages",
        type=["png", "jpg", "jpeg"] if job else ["pdf"], max_upload_size=5,
        key=f"{prefix}_upload_{version}", on_change=reset,
    )
    return Source(name=upload.name, data=upload.getvalue()) if upload else Source()


def attempt(operation, message):
    try:
        with st.spinner(message):
            return operation()
    except (GeminiCheckError, InputError) as exc:
        st.error(str(exc), icon=":material/info:")
    except Exception:
        st.error("Analysis paused. Check the file or text and try again.", icon=":material/info:")
    return None


def job_entry():
    state = st.session_state
    with st.container(border=True, key="entry"):
        st.subheader(":material/document_scanner: Job analysis", anchor=False)
        source = source_input(True)
        consent = st.checkbox(
            "I agree to send this posting to Google Gemini for extraction and risk analysis.",
            key="job_consent",
        )
        ready = bool(source.text.strip() or source.data)
        if st.button("Analyze Job", icon=":material/radar:", type="primary",
                     width="stretch", disabled=not (ready and consent)):
            state.pop("report", None)
            reset_cv()
            state.report = attempt(
                lambda: analyze_job(source, source.fingerprint if consent else None, credential()),
                "Reviewing the posting and checking recruitment guidance…",
            )
    return source


def examples():
    with st.container(border=True, key="examples"):
        st.subheader(":material/layers: Sample postings", anchor=False)
        st.caption("Try the analysis with a fictional job.")
        icons = ["gpp_bad", "warning_amber", "shield"]
        for i, label in enumerate(JOBS):
            st.button(label, key=f"demo{i}", icon=f":material/{icons[i]}:",
                      width="stretch", on_click=sample_job, args=(label,))
    with st.container(border=True, key="privacy"):
        st.markdown("**:material/lock_outline: &nbsp; Before you share**")
        st.caption("Remove IDs, bank details and private contacts. Files stay in session memory. Gemini receives content only with your consent.")


def cv_section(report, source):
    state = st.session_state
    if not eligible(report, source):
        with st.container(border=True, key="locked"):
            st.markdown("**:material/lock: &nbsp; CV compatibility**")
            st.caption("CV comparison stays locked until this posting receives a Low Risk assessment.")
        return
    with st.container(border=True, key="fit"):
        st.subheader(":material/description: CV compatibility", anchor=False)
        st.button("Use synthetic sample CV", on_click=sample_cv, icon=":material/person:")
        cv = source_input(False)
        consent = st.checkbox(
            "I agree to send this CV text and the current posting to Google Gemini for comparison.",
            key="cv_consent",
        )
        if st.button("Compare CV", type="primary", width="stretch",
                     disabled=not (consent and (cv.data or cv.text.strip()))):
            state.pop("comparison", None)
            pair = (source.fingerprint, cv.fingerprint) if consent else None
            state.comparison = attempt(
                lambda: compare_cv(report, source, cv, pair, credential()),
                "Comparing skills and checking CV evidence…",
            )
        if state.get("comparison"):
            cv_results(state.comparison)


def render_app():
    st.set_page_config(page_title=f"{APP_NAME} | {TAGLINE}", page_icon=":material/shield:", layout="wide")
    ui = Path(__file__).parent
    header = (ui / "header.html").read_text(encoding="utf-8")
    shield = b64encode((ui / "shield.svg").read_bytes()).decode("ascii")
    st.html(header.replace("SHIELD_ASSET", shield))
    left, right = st.columns([1.8, 1], gap="medium")
    with left:
        source = job_entry()
    with right:
        examples()
    report = st.session_state.get("report")
    if report and report.fingerprint == source.fingerprint:
        job_results(report, bool(source.name))
    cv_section(report, source)
    with st.expander("Scoring, privacy and limitations", icon=":material/info:"):
        st.write("Start at 100. Subtract 35 for upfront fees, 30 for banking requests, "
                 "15 each for implausible pay and missing employer identity, and 10 each "
                 "for a suspicious email domain, messaging-only hiring and unusual pressure.")
        st.write("0–39 High Risk · 40–74 Suspicious · 75–100 Low Risk. Critical requests "
                 "or insufficient information prevent Low Risk. A personal email address "
                 "or use of WhatsApp alone does not establish fraud.")
        st.write("Scores are heuristics. Gemini can misread a screenshot or miss a warning. "
                 "No independent employer checks are performed. Verify the role yourself.")
        st.write("The app keeps inputs and results in session memory. Only submit content "
                 "you are willing to share under [Google’s API terms](https://ai.google.dev/gemini-api/terms).")
    st.button("Clear session inputs", type="tertiary", on_click=sample_job, args=(None,), icon=":material/delete:")
    st.caption("Aspire Pakistan / Pak Angels  ·  Generative & Agentic AI  ·  Cohort 12")
