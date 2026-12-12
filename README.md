# Resume Screening Tool (HireLens)

I built this app to compare PDF, DOCX, and TXT resumes against a job description and show *why* a candidate scored the way they did. It is meant as a helper for initial screening, not an automated hiring system.

## What it does

- Reads text from PDFs (`pdfplumber`), Word docs including tables (`python-docx`), and `.txt` files. Scanned image-only PDFs are rejected since I didn't add OCR.
- Extracts technical skills, education details (degree, branch, year), work experience, and labeled project sections.
- Scores candidates using a weighted heuristic (default 50% skills, 20% education, 15% experience, 15% TF-IDF text similarity) and renormalizes weights if education or experience isn't found in the resume.
- Shows clickable per-skill evidence (exact match, synonym/alias match, partial/adjacent skill, or uncertain keyword-only), resume quality feedback, blind screening mode (hides names and contact info), a Dashboard Skill Coverage heatmap, Compare Candidates radar chart, interview questions, SQLite run/feedback history, and CSV/PDF exports.

![HireLens Dashboard](reports/hirelens_ui.png)

![HireLens Radar Comparison](reports/hirelens_radar.png)

## A couple of bugs I had to fix

1. Early on, `extract_skills()` matched `"c"` inside `"react"` and `"go"` inside `"django"`. Adding custom word-boundary regexes fixed those false positives.
2. Experience parsing originally picked up `"4 years B.Tech"` as 4 years of work experience, and `"2021"` on a university line got missed by the education parser. I updated `extractor.py` to skip degree lines when counting work years and to check both degree and university lines for graduation years.
3. In Blind Screening mode, passing a single evidence line to `redact_personal_info()` wiped the whole line because that function redacts the first line as a candidate name. I added `redact_inline_pii()` to mask only emails, URLs, and phone numbers in excerpts.

## How to run

```powershell
cd resume_screening
.\.venv\Scripts\Activate.ps1
python -m streamlit run app.py --server.port 8502
```

Run tests:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s . -p "test_*.py" -v
```

## Author
**Archit Srivastava** · GitHub: [architcoder1234](https://github.com/architcoder1234)
