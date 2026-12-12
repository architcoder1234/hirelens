# HireLens — Technical Explanation & Contributions

## Architecture & Modules
- `extractor.py`: Multi-format text extraction (`pdfplumber`, `python-docx` paragraphs & tables, UTF-8 TXT), boundary-safe skill/alias matching, `extract_education_details()`, `extract_experience_details()` (filtering degree durations & internships, parsing `X years Y months` and date ranges), and labeled project extraction.
- `jd_analyzer.py`: Parses JD skills, education levels/fields, and minimum experience.
- `candidate_scoring.py`: Configurable weighted scoring (`50/20/15/15` default) with missing-evidence renormalization and field-relevance checks.
- `semantic_similarity.py` & `nlp_preprocessing.py`: Contact-string removal + curated domain-synonym normalization + TF-IDF cosine similarity.
- `evidence_analyzer.py`: Sentence-level requirement evidence, skill gap analysis, separate resume-quality scoring, and interview question generation.
- `blind_screening.py`: PII redaction and anonymous candidate labeling.
- `screening_history.py` & `reports.py`: SQLite storage (runs + manual recruiter feedback) and CSV/PDF report generation.
