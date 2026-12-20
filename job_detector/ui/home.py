"""One session per application journey. Input edits revoke prior consent."""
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
                    horizontal=True, key=prefix + "_mode", on_change=reset)
    if mode == "Paste text":
        text = st.text_area(
            "Job description" if job else "CV text", key=prefix + "_text", height=196,
            max_chars=JOB_LIMIT if job else CV_LIMIT, on_change=reset,
            placeholder=("Paste the full posting, including the employer, duties and how to apply…"
                         if job else "Include your skills, education, projects and experience…"),
        )
        return Source(text=text)
    version = st.session_state.get(prefix + "_version", 0)
    upload = st.file_uploader(
        "PNG or JPEG · Up to 12 megapixels" if job else "Text PDF · Up to 8 pages",
        type=["png", "jpg", "jpeg"] if job else ["pdf"], max_upload_size=5,
        key=f"{prefix}_upload_{version}", on_change=reset,
    )
    return Source(name=upload.name, data=upload.getvalue()) if upload else Source()


def attempt(operation, message):
    try:
        with st.spinner(message):
            return operation()
    except (GeminiCheckError, InputError) as exc:
        st.error(str(exc))
    except Exception:
        st.error("Analysis could not finish. Check your input and try again later.")
    return None


def job_entry():
    state = st.session_state
    with st.container(border=True, key="entry"):
        st.subheader("01  /  Job posting", anchor=False)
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
                "Checking the posting against recruitment guidance…",
            )
    return source


def examples():
    with st.container(border=True, key="examples"):
        st.subheader("Try a sample", anchor=False)
        st.caption("Choose a synthetic posting, then analyze it with Gemini.")
        icons = ["report", "warning", "code"]
        for i, label in enumerate(JOBS):
            st.button(label, key=f"demo{i}", icon=f":material/{icons[i]}:",
                      width="stretch", on_click=sample_job, args=(label,))
        st.divider()
        st.markdown("**:material/shield_lock:  Before you share**")
        st.caption("Remove ID numbers, banking details and private contacts. Files stay in session memory. Google handles submitted content under its API terms.")


def cv_section(report, source):
    state = st.session_state
    if not eligible(report, source):
        with st.container(border=True, key="locked"):
            st.subheader("02  /  CV compatibility", anchor=False)
            st.caption(":material/lock:  CV comparison is locked. Only a Low Risk result for this posting unlocks it.")
        return
    with st.container(border=True, key="fit"):
        st.subheader("02  /  CV compatibility", anchor=False)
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
    st.set_page_config(page_title=f"{APP_NAME} | {TAGLINE}", page_icon="🛡️", layout="wide")
    st.html(Path(__file__).with_name("header.html"))
    left, right = st.columns([1.65, 1], gap="medium")
    with left:
        source = job_entry()
    with right:
        examples()
    report = st.session_state.get("report")
    if report and report.fingerprint == source.fingerprint:
        job_results(report, bool(source.name))
    cv_section(report, source)
    with st.expander("Scoring, privacy and limitations"):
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
    st.button("Clear session inputs", on_click=sample_job, args=(None,), icon=":material/delete:")
    st.caption("Aspire Pakistan / Pak Angels  ·  Generative & Agentic AI  ·  Cohort 12")
