"""Only static labels, calculated numbers and curated links use Markdown."""
import streamlit as st

from job_detector.workflows.risk import ACTIONS, HIGH, LABELS, LOW, REVIEW, WEIGHTS


def job_results(report, from_image):
    risk, job = report.risk, report.job
    with st.container(border=True, key="review"):
        st.subheader("Risk assessment", anchor=False)
        left, right = st.columns([1, 2])
        left.metric("Legitimacy score", f"{risk.score} / 100")
        left.progress(risk.score)
        {HIGH: right.error, REVIEW: right.warning, LOW: right.success}[risk.level](
            f"**{risk.level}**  \n{ACTIONS[risk.level]}"
        )
        if risk.critical:
            st.error("Critical request detected. CV comparison is blocked regardless of score.")
        if risk.insufficient:
            st.warning("Insufficient detail for Low Risk. Confirm the employer, role and hiring process.")
        st.caption("This heuristic score is not a scientifically validated probability. The employer and role have not been independently verified.")
        st.text(f"{job.title or 'Title not provided'}  •  {job.company or 'Company not provided'}")
        st.text(job.summary)
        if from_image:
            with st.expander("Check the extracted posting"):
                st.text(report.posting)
        st.divider()
        red, green = st.columns(2, gap="large")
        with red:
            st.markdown("#### :red[Red flags]")
            if not job.company:
                st.markdown("**Employer unnamed · −15**")
                st.text("No employer name was identified. Confirm who is hiring.")
            if not report.flags and job.company:
                st.caption("No scored warning signs detected.")
            for code, item in report.flags.items():
                st.markdown(f"**{LABELS[code]} · −{WEIGHTS[code]}**")
                st.text(item.explanation)
                st.text(f"“{item.quote}”")
        with green:
            st.markdown("#### :green[Positive indicators]")
            if not job.positives:
                st.caption("No positive indicators identified.")
            for item in job.positives:
                st.text(item.explanation)
                st.text(f"“{item.quote}”")
        st.divider()
        st.subheader("Three questions for the recruiter", anchor=False)
        for i, question in enumerate(job.questions, 1):
            st.text(f"{i}.  {question}")
        with st.expander(f"Supporting guidance · {len(report.references)} retrieved"):
            if not report.references:
                st.caption("No local guidance met the relevance threshold.")
            for doc in report.references:
                st.markdown(f"**{doc.title}** · [{doc.source}]({doc.url})")
                st.text(doc.text)
                st.caption(f"Reviewed {doc.reviewed} · {doc.id}")


def points(title, values):
    st.markdown(f"**{title}**")
    if not values:
        st.caption("None identified.")
    for item in values:
        st.text(f"•  {item}")


def cv_results(result):
    st.divider()
    st.metric("CV compatibility", f"{result.score} / 100")
    st.progress(result.score)
    st.caption("Estimated fit based on the text provided. Check each example against your CV.")
    st.text(result.recommendation)
    left, right = st.columns(2, gap="large")
    with left:
        points("Matching skills", [f"{m.skill} — “{m.cv_quote}”" for m in result.matches])
        points("Relevant experience", result.experience_quotes)
        st.markdown("**Qualification alignment**")
        st.text(result.alignment)
    with right:
        points("Required skills missing from the CV", result.missing_required)
        points("Preferred qualification gaps", result.preferred_gaps)
        points("Learning priorities", result.priorities)
    points("Ways to improve your application", result.improvements)
