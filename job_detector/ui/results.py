"""Keep model and user content in plain text. Only local labels use HTML."""
import streamlit as st

from job_detector.workflows.risk import ACTIONS, HIGH, LABELS, LOW, REVIEW, WEIGHTS

BADGES = {
    HIGH: '<span class="jd-level jd-high">High Risk</span>',
    REVIEW: '<span class="jd-level jd-review">Suspicious</span>',
    LOW: '<span class="jd-level jd-low">Low Risk</span>',
}


def score_card(label, score, level=None):
    with st.container(key="score" if level else "matchscore"):
        st.metric(label, f"{score} / 100")
        st.progress(score)
        if level:
            st.html(BADGES[level])


def indicators(report):
    flags, positives = st.columns(2, gap="medium")
    with flags:
        count = len(report.flags) + int(not report.job.company)
        st.subheader(f"Red flags · {count}", anchor=False)
        if not report.job.company:
            with st.container(key="evidence_missing"):
                st.markdown(f"**Employer unnamed · −{WEIGHTS['missing_company']}**")
                st.text("Confirm who is hiring before sharing any information.")
        if not count:
            st.caption("No scored warning signs detected.")
        for code, item in report.flags.items():
            with st.container(key=f"evidence_{code}"):
                st.markdown(f"**{LABELS[code]} · −{WEIGHTS[code]}**")
                st.text(item.explanation)
                st.text(f"“{item.quote}”")
    with positives:
        st.subheader(f"Positive indicators · {len(report.job.positives)}", anchor=False)
        if not report.job.positives:
            st.caption("No positive indicators identified.")
        for i, item in enumerate(report.job.positives):
            with st.container(key=f"evidence_positive{i}"):
                st.text(item.explanation)
                st.text(f"“{item.quote}”")


def job_results(report, from_image):
    risk, job = report.risk, report.job
    with st.container(border=True, key="review"):
        st.subheader("Risk assessment", anchor=False)
        left, right = st.columns([1, 2], gap="medium")
        with left:
            score_card("Legitimacy score", risk.score, risk.level)
        with right:
            st.text(f"{job.title or 'Title not provided'}  ·  {job.company or 'Company not provided'}")
            st.text(job.summary)
            st.markdown("**Recommended next step**")
            st.text(ACTIONS[risk.level])
        if risk.critical:
            st.markdown("**Critical request detected.** CV comparison is blocked regardless of score.")
        if risk.insufficient:
            st.markdown("**Limited information.** Confirm the employer, role and hiring process.")
        st.caption("The score is a heuristic, not a validated probability. The employer and role have not been independently verified.")
        if from_image:
            with st.expander("Review extracted text", icon=":material/image:"):
                st.text(report.posting)
        st.divider()
        indicators(report)
        st.divider()
        st.subheader("Questions to ask the recruiter", anchor=False)
        with st.container(key="questions"):
            for question in job.questions:
                st.text(question)
        with st.expander(f"Sources and guidance · {len(report.references)}", icon=":material/menu_book:"):
            if not report.references:
                st.caption("No local guidance met the relevance threshold.")
            for i, doc in enumerate(report.references):
                if i:
                    st.divider()
                st.markdown(f"**{doc.title}**")
                st.text(doc.text)
                st.markdown(f"[{doc.source} ↗]({doc.url})")
                st.caption(f"Reviewed {doc.reviewed} · {doc.id}")


def points(title, values):
    st.markdown(f"**{title}**")
    if not values:
        st.caption("None identified.")
    for item in values:
        st.text(f"•  {item}")


def cv_results(result):
    st.divider()
    left, right = st.columns([1, 2], gap="medium")
    with left:
        score_card("CV compatibility", result.score)
    with right:
        st.subheader("Application recommendation", anchor=False)
        st.text(result.recommendation)
        st.caption("Estimated fit based on the text provided. Check each example against your CV.")
    st.divider()
    left, right = st.columns(2, gap="medium")
    with left:
        st.subheader("Evidence from your CV", anchor=False)
        points("Matching skills", [f"{m.skill} — “{m.cv_quote}”" for m in result.matches])
        points("Relevant experience", result.experience_quotes)
        st.markdown("**Qualification alignment**")
        st.text(result.alignment)
    with right:
        st.subheader("Gaps to address", anchor=False)
        points("Required skills missing from the CV", result.missing_required)
        points("Preferred qualification gaps", result.preferred_gaps)
        points("Learning priorities", result.priorities)
    st.divider()
    points("Ways to improve your application", result.improvements)
