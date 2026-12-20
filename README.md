# JOB DETECTOR AI

**Verify Before You Apply.**

Aspire Pakistan / Pak Angels · Generative & Agentic AI Cohort 12 midterm

Students and fresh graduates can review a job or internship for recruitment
risks, ask the recruiter three follow-up questions and compare a CV when the
posting qualifies as Low Risk. The application evaluates supplied content.
It cannot confirm an employer's identity, the vacancy or its safety.

## Run locally

Run from the repository root in PowerShell. The existing Python 3.14.2 virtual
environment contains the direct dependencies pinned in `requirements.txt`.
Keep `GEMINI_API_KEY` in the private Streamlit secrets configuration. Opening
the app requires no Gemini call.

```powershell
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

Open the local URL shown by Streamlit. Press Ctrl+C to stop the server.

## Demo

1. Select a synthetic sample or enter a posting. The three samples demonstrate
   a recruitment scam, a suspicious internship and a software internship.
   Each sample fills the editable text area and runs through the same pipeline.
2. Review the text, grant consent and click **Analyze Job**. For a screenshot,
   Gemini first transcribes the image. Check the transcript in the report.
3. Review the score, classification, quoted evidence and next action. Expand
   the guidance panel for the actual local references sent with the posting.
4. For a Low Risk result only, enter a CV or choose the synthetic student CV.
   Grant separate consent to send the CV text and posting, then click **Compare CV**.
   Check the match evidence, gaps and suggestions against your own experience.
5. Edit the posting to start over, or use **Clear session inputs**.

## How the assessment works

Gemini identifies contextual indicators and supplies excerpts. Python checks
the excerpts against the input after normalizing case and whitespace. It also
looks for explicit payment and credential requests. One deduction applies per
category, starting at 100 with a floor of zero.

| Indicator | Points deducted |
| --- | ---: |
| Upfront recruitment payment | 35 |
| Sensitive banking request | 30 |
| Implausible salary | 15 |
| Missing company identity | 15 |
| Suspicious email domain in context | 10 |
| Recruitment exclusively by messaging | 10 |
| Unusual urgency | 10 |

High Risk covers 0–39 and Suspicious covers 40–74. Both block CV processing.
Scores of 75–100 qualify for Low Risk only when no critical indicator is
present and the posting has sufficient information. Fees and banking requests
are critical. Missing title or employer, fewer than 20 words, or an insufficient
context finding prevent Low Risk. The override preserves the score and sets
a minimum classification of Suspicious. For example, an unnamed employer
alone gives 85 with CV access blocked. Personal email and messaging apps alone
do not establish fraud. The score is a heuristic, not a validated probability.

The separate CV score is a Gemini estimate bounded to 0–100. The model compares
the CV with required and preferred criteria. Each matching skill must include
a CV excerpt. The app checks these strings and the relevant experience excerpts
before showing results. A quote can still be interpreted incorrectly. Review
all recommendations and claim only skills and experience you actually have.

## Local evidence and architecture

The library has 20 reviewed entries. Its sources are the FTC guides to
[job scams](https://consumer.ftc.gov/articles/job-scams) and
[student job searches](https://consumer.ftc.gov/consumer-alerts/2025/05/college-students-avoid-scammers-while-you-job-hunt)
and FBI IC3 alerts about
[imitation job listings](https://www.ic3.gov/PSA/2020/PSA200121) and
[remote task scams](https://www.ic3.gov/PSA/2024/PSA240604).
These US sources describe general patterns and do not verify individual postings
or provide Pakistan-specific legal guidance.

The retriever fits scikit-learn TF-IDF on guidance titles and text using words
and word pairs. Cosine similarity selects up to three entries scoring at least
0.10. Only those entries go into the analysis prompt. The UI links directly to
their curated sources. A weak or empty match yields no citations. Only the public
index is cached. Restart the server after editing the JSON.

```text
streamlit_app.py               Streamlit entry point
.streamlit/config.toml         Dark violet theme and server settings
data/knowledge_base.json       Curated guidance and provenance
job_detector/
  config.py, samples.py        Model settings and fictional inputs
  ingestion/files.py           Pillow and PyPDF processing
  models/analysis.py           Strict Pydantic job, OCR and CV contracts
  models/health.py             Connectivity contract
  rag/retrieve.py              TF-IDF index and cosine ranking
  services/gemini.py           google-genai calls and safe errors
  services/prompts.py          Fixed instructions per task
  workflows/risk.py            Indicator checks, deductions and risk policy
  workflows/analyze.py         Consent, evidence checks and CV authorization
  ui/                          home.py, results.py, header.html and shield.svg
scripts/                       Local startup and opt-in API checks
tests/                         File, workflow, UI and Gemini tests
AGENTS.md                      Implementation and privacy requirements
pytest.ini, requirements.txt   Test discovery and direct dependency pins
```

The project connects Week 1 opportunity discovery with Week 2 Streamlit
development and Week 3 retrieval-augmented generation.

## Privacy, limits and failure behavior

- Remove contact details, identity numbers, credentials and financial data
  before sharing. Uploads reach the Streamlit server in memory. App code does
  not permanently save files, CVs, transcripts or reports. Session memory can
  remain until cleared or expired. Content sent to Gemini is subject to
  [Google's API terms](https://ai.google.dev/gemini-api/terms).
- Job and CV consent are separate. Posting changes clear results and consent.
  CV edits clear the comparison and its consent. The backend compares the
  current input fingerprint and recomputes eligibility before parsing a CV.
- Uploads are limited to 5 MB each. A single PNG or JPEG may have up to 12
  megapixels and 10,000 pixels per side. It is re-encoded without metadata
  and resized to fit 3,072 pixels per side. Job text is limited to 12,000
  characters. CVs up to 20,000 characters can be pasted or extracted from
  unencrypted text PDFs of 1–8 pages. Scanned PDFs require pasted text.
- Fixed instructions, serialized data, disabled function calling, checks for
  common analyzer directives and strict output validation reduce injection risk.
  They cannot guarantee complete detection. Generated content is rendered as
  text. No scraping, automatic investigation or code execution is provided.
- The default model is `gemini-3.5-flash-lite`. A pasted job uses one generation,
  a screenshot uses two and a CV comparison uses one. Each generation has a
  30-second timeout per attempt. Analysis retries HTTP 503 once after two seconds.
  Run Streamlit in an environment with outbound HTTPS access to Gemini.
  Windows socket error 10013 indicates a local permission denial. Check the
  server process permissions before changing API credentials.
  A failed or invalid job response keeps CV access locked. Review input
  or retry later if the provider is unavailable.
- English text works best. OCR errors, vocabulary mismatch and model variability
  can affect results. The application cannot detect every scam.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m scripts.smoke_app
```

Pytest uses offline mocks. The smoke check starts and stops a temporary
loopback server. The following optional commands use real Gemini quota and
only synthetic content. The first checks text plus an inline PNG. The second
checks the software internship and conditionally compares the sample CV.

```powershell
.\.venv\Scripts\python.exe -m scripts.check_gemini
.\.venv\Scripts\python.exe -m scripts.check_mvp
```

## Streamlit Community Cloud

[Open Job Detector AI](https://job-detector-ai.streamlit.app).
Keep the public Streamlit config, shield asset and knowledge base in Git.
Never commit the local secrets file or virtual environment.
Use the repository `tahashk7222/job-detector-ai`, branch `main` and
entry point `streamlit_app.py` in Community Cloud. Use Advanced settings to
select Python 3.14 and set `GEMINI_API_KEY` privately. See the
[Community Cloud deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).
Confirm the cloud build and run a synthetic demo before distributing the URL.
Local dependency checks do not establish cloud wheel availability. Public use
shares the owner's API quota. This MVP has no authentication or user rate limits.
