# Technical Interview & Architecture Notes — Resume Screening Tool (HireLens)

## What my project actually is
It's a Streamlit tool that reads PDF, DOCX, and TXT resumes and compares them against a pasted job description. I wanted to avoid a "black box" score, so it breaks down *why* a candidate got their score and links each matched skill back to the actual line in the resume.

## How the scoring works (and its limits)
- The default weights are 50% skills, 20% education, 15% experience, and 15% text similarity (`candidate_scoring.py`).
- It's a heuristic index, not a hiring probability. If education or experience isn't found in the resume, I leave it as `None` (Not detected) and renormalize the remaining weights instead of giving a 0. That way a missing section doesn't automatically tank someone.
- For education, if the JD asks for Computer Science and the candidate has a PhD in History, `score_candidate()` gives `0.5` instead of `1.0` so an unrelated higher degree doesn't get full marks. I'm not sure my `_TECH_FIELDS` list covers every branch name yet, so that's easy to tweak later.
- Text similarity (`semantic_similarity.py`) is just a curated synonym map + TF-IDF cosine similarity, not a transformer model like SBERT.

## Key features I built
- **Evidence-Based Matching (`evidence_analyzer.py`):** Classifies each JD skill as `Exact Match` (in Experience/Projects), `Semantic Match` (via alias/synonym in context), `Partial Match` (adjacent skill like Flask for Django), `Uncertain Match` (only in a bare Skills list), or `Not Detected`.
- **Resume Quality vs. Suitability:** `analyze_resume_quality()` checks missing headings, numbers/metrics, and passive phrasing separately so formatting doesn't lower the match score.
- **Blind Screening (`blind_screening.py`):** Hides candidate filenames and masks emails, phones, and URLs.
- **Interview Questions & Feedback:** Generates 4 categories of questions from the resume and saves manual recruiter decisions (`Good match`, `Needs further review`, `Not a match`) to SQLite (`screening_history.py`).

## Known limitations & tests
- Scanned/image-only PDFs fail with a message asking for OCR since I didn't include Tesseract/OCR.
- 62 unit & `AppTest` checks pass (covering PDF/DOCX/TXT extraction, Blind Mode, Dashboard sample preview, Candidate Results, and Compare Candidates radar flow).

## UI Screenshots

![HireLens UI](reports/hirelens_ui.png)

![HireLens Radar](reports/hirelens_radar.png)
