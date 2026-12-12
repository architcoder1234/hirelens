"""
Text extraction and structured evidence parsing for resumes and job descriptions.
Uses curated vocabularies and boundary-safe regex patterns rather than a heavy NER model.
"""

from __future__ import annotations

import io
import re
from datetime import datetime

import docx
import pdfplumber


# Curated skills list. Easy to edit, though obviously won't catch brand-new frameworks unless added.
SKILLS_VOCAB = {
    # Languages
    "python", "java", "c++", "c#", "c", "javascript", "typescript", "go", "rust", "sql", "r",
    # Web & Backend
    "django", "flask", "fastapi", "react", "next.js", "angular", "vue", "node.js",
    "express", "spring boot", "html", "css", "bootstrap", "tailwind", "rest api", "graphql",
    "microservices",
    # AI / ML / Data
    "machine learning", "deep learning", "nlp", "computer vision", "tensorflow", "pytorch",
    "scikit-learn", "pandas", "numpy", "opencv", "streamlit", "hugging face", "langchain",
    "llm", "rag", "excel", "power bi", "tableau", "spark", "hadoop", "etl", "airflow",
    "snowflake", "kafka",
    # Databases & Search
    "mongodb", "postgresql", "mysql", "firebase", "redis", "elasticsearch",
    # Cloud, DevOps & Testing
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "jenkins", "ci/cd",
    "git", "github", "linux", "pytest", "selenium", "playwright",
    # Core CS & Mobile
    "data structures", "algorithms", "oop", "system design", "agile", "scrum",
    "android", "kotlin", "swift",
}

# Common resume spellings and abbreviations mapped to canonical vocabulary labels.
SKILL_ALIASES = {
    "nodejs": "node.js",
    "node js": "node.js",
    "nextjs": "next.js",
    "next js": "next.js",
    "reactjs": "react",
    "react.js": "react",
    "vuejs": "vue",
    "vue.js": "vue",
    "angularjs": "angular",
    "golang": "go",
    "cpp": "c++",
    "scikit learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "k8s": "kubernetes",
    "postgres": "postgresql",
    "postgre sql": "postgresql",
    "rest apis": "rest api",
    "restful api": "rest api",
    "restful apis": "rest api",
    "ci cd": "ci/cd",
    "machine-learning": "machine learning",
    "deep-learning": "deep learning",
    "natural language processing": "nlp",
    "powerbi": "power bi",
    "amazon web services": "aws",
    "google cloud": "gcp",
    "google cloud platform": "gcp",
    "huggingface": "hugging face",
    "object oriented programming": "oop",
    "object-oriented programming": "oop",
    "js": "javascript",
    "ts": "typescript",
}

DEGREE_PATTERNS = [
    ("ph.d", r"(?:ph\.?\s*d\.?|doctorate)"),
    ("m.tech", r"(?:m\.?\s*tech|master of technology)"),
    ("m.sc", r"(?:m\.?\s*sc|master of science)"),
    ("mba", r"\bm\.?\s*b\.?\s*a\.?\b"),
    ("mca", r"\bm\.?\s*c\.?\s*a\.?\b"),
    ("master", r"\bmaster(?:'s|s)?\b"),
    ("b.tech", r"(?:b\.?\s*tech|bachelor of technology)"),
    ("b.e.", r"(?:\bb\.?\s*e\.?\b|bachelor of engineering)"),
    ("b.sc", r"(?:b\.?\s*sc|bachelor of science)"),
    ("bca", r"\bb\.?\s*c\.?\s*a\.?\b"),
    ("bachelor", r"\bbachelor(?:'s|s)?\b"),
]

FIELD_PATTERNS = [
    "computer science", "information technology", "software engineering",
    "data science", "artificial intelligence", "machine learning",
    "electronics", "electrical engineering", "mechanical engineering",
    "civil engineering", "commerce", "business administration", "finance",
    "history", "literature", "arts", "mathematics", "physics",
]

PROJECT_SECTION_HEADINGS = {
    "project", "projects", "academic projects", "personal projects",
    "selected projects", "project experience",
}
PROJECT_SECTION_ENDINGS = {
    "experience", "work experience", "employment", "education",
    "skills", "technical skills", "certifications", "achievements",
    "publications", "summary", "professional summary", "profile",
}

_MONTH_MAP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
    "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}


def read_file(uploaded_file) -> str:
    """Extract text from a PDF, DOCX, or UTF-8 TXT upload."""
    name = getattr(uploaded_file, "name", "")
    if not name:
        raise ValueError("Uploaded file must have a filename.")
    suffix = name.lower().rsplit(".", 1)[-1] if "." in name else ""
    if suffix not in {"pdf", "docx", "txt"}:
        raise ValueError("Unsupported file type. Upload a PDF, DOCX, or TXT file.")

    if hasattr(uploaded_file, "getvalue"):
        data = uploaded_file.getvalue()
    elif hasattr(uploaded_file, "read"):
        data = uploaded_file.read()
    else:
        raise ValueError("Uploaded file does not provide readable file data.")
    if not data:
        raise ValueError(f"{name} is empty.")

    if suffix == "pdf":
        return _read_pdf(data)
    if suffix == "docx":
        return _read_docx(data)
    try:
        decoded = data.decode("utf-8-sig").strip()
    except UnicodeDecodeError as error:
        raise ValueError(f"{name} is not valid UTF-8 text.") from error
    if not decoded:
        raise ValueError(f"{name} contains no text.")
    return decoded


def _read_pdf(data: bytes) -> str:
    text = []
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text.append(page_text.strip())
    except Exception as error:
        raise ValueError("Could not read this PDF. Check that it is a valid, non-password-protected PDF.") from error
    extracted = "\n".join(part for part in text if part)
    if not extracted:
        raise ValueError("No selectable text found in this PDF. Scanned PDFs require OCR, which is not enabled.")
    return extracted


def _read_docx(data: bytes) -> str:
    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as error:
        raise ValueError("Could not read this DOCX. Check that it is a valid Word document.") from error
    parts = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    if not parts:
        raise ValueError("No text found in this DOCX.")
    return "\n".join(parts)


def extract_skills(text: str) -> set[str]:
    """Find curated skills and common aliases, returning canonical labels."""
    if not isinstance(text, str):
        raise TypeError("Resume or job-description text must be a string.")
    text_lower = text.lower()
    found = set()
    candidates = [(skill, skill) for skill in SKILLS_VOCAB]
    candidates.extend(SKILL_ALIASES.items())

    for spelling, canonical in candidates:
        right_boundary = r"(?![a-zA-Z0-9])"
        if spelling == "c":
            right_boundary = r"(?![a-zA-Z0-9+#])"
        pattern = r"(?<![a-zA-Z0-9])" + re.escape(spelling) + right_boundary
        if re.search(pattern, text_lower):
            found.add(canonical)
    return found


def extract_education_details(text: str) -> dict:
    """Extract degree types, fields/branches, institutions, and graduation years."""
    if not isinstance(text, str):
        raise TypeError("Text must be a string.")
    text_lower = text.lower()
    degrees = []
    for label, pattern in DEGREE_PATTERNS:
        if re.search(r"(?<![a-zA-Z0-9])" + pattern + r"(?![a-zA-Z0-9])", text_lower):
            degrees.append(label)

    fields = [
        field for field in FIELD_PATTERNS
        if re.search(r"(?<![a-zA-Z0-9])" + re.escape(field) + r"(?![a-zA-Z0-9])", text_lower)
    ]

    institutions = []
    years = []
    for line in text.splitlines():
        clean = line.strip()
        lower_line = clean.lower()
        is_edu_context = any(k in lower_line for k in ("university", "institute", "college", "iit ", "nit ", "iiit ")) or any(
            re.search(r"(?<![a-zA-Z0-9])" + p + r"(?![a-zA-Z0-9])", lower_line) for _, p in DEGREE_PATTERNS
        )
        if any(k in lower_line for k in ("university", "institute", "college", "iit ", "nit ", "iiit ")):
            if clean not in institutions:
                institutions.append(clean[:120])
        if is_edu_context:
            for yr in re.findall(r"\b(19\d{2}|20[0-3]\d)\b", clean):
                if yr not in years:
                    years.append(yr)

    return {
        "degrees": sorted(set(degrees)),
        "fields": sorted(set(fields)),
        "institutions": institutions[:3],
        "years": years[:3],
    }


def extract_education(text: str) -> str:
    """Return a comma-separated summary of detected degrees."""
    details = extract_education_details(text)
    return ", ".join(details["degrees"])


def extract_experience_details(text: str) -> dict:
    """Extract work experience years and supporting evidence, ignoring degree/project durations."""
    if not isinstance(text, str):
        raise TypeError("Text must be a string.")

    current_year = datetime.now().year
    durations_years: list[float] = []
    evidence: list[str] = []
    internships: list[str] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        lower = line.lower()

        # Skip lines that clearly describe degree duration (e.g., "4 years B.Tech").
        is_edu_line = any(
            re.search(r"(?<![a-zA-Z0-9])" + p + r"(?![a-zA-Z0-9])", lower)
            for _, p in DEGREE_PATTERNS
        )
        if is_edu_line and "experience" not in lower:
            continue

        if "intern" in lower:
            internships.append(line[:140])
            continue

        # "2 years and 6 months" / "2 years 6 months"
        ym_match = re.search(
            r"\b(\d{1,2})\+?\s*(?:years?|yrs?)\s*(?:and\s*)?(\d{1,2})\s*(?:months?|mos?)\b",
            lower,
        )
        if ym_match:
            yrs = int(ym_match.group(1))
            mos = int(ym_match.group(2))
            if 0 <= yrs <= 45 and 0 <= mos < 12:
                durations_years.append(yrs + mos / 12.0)
                evidence.append(line[:140])
                continue

        # "3+ years" or "2.5 years"
        yr_match = re.search(r"\b(\d{1,2}(?:\.\d+)?)\+?\s*(?:years?|yrs?)\b", lower)
        if yr_match:
            val = float(yr_match.group(1))
            if 0 < val <= 45:
                durations_years.append(val)
                evidence.append(line[:140])
                continue

        # Employment date ranges: "Jan 2021 - Mar 2024" or "2020 - Present"
        month_range = re.search(
            r"\b(" + "|".join(_MONTH_MAP) + r")\s+(\d{4})\s*(?:-|–|—|to)\s*(?:("
            + "|".join(_MONTH_MAP) + r")\s+(\d{4})|present|current)\b",
            lower,
        )
        if month_range:
            s_mo = _MONTH_MAP[month_range.group(1)]
            s_yr = int(month_range.group(2))
            if month_range.group(3):
                e_mo = _MONTH_MAP[month_range.group(3)]
                e_yr = int(month_range.group(4))
            else:
                e_mo = datetime.now().month
                e_yr = current_year
            total_months = (e_yr - s_yr) * 12 + (e_mo - s_mo)
            if 1 <= total_months <= 45 * 12:
                durations_years.append(total_months / 12.0)
                evidence.append(line[:140])
                continue

        year_range = re.search(r"\b(19\d{2}|20[0-3]\d)\s*(?:-|–|—|to)\s*(19\d{2}|20[0-3]\d|present|current)\b", lower)
        if year_range:
            s_yr = int(year_range.group(1))
            e_yr = current_year if year_range.group(2) in {"present", "current"} else int(year_range.group(2))
            diff = e_yr - s_yr
            if 0 < diff <= 45:
                durations_years.append(float(diff))
                evidence.append(line[:140])

    years_value = int(round(max(durations_years))) if durations_years else "Not detected"
    return {
        "years": years_value,
        "evidence": evidence[:5],
        "internships": internships[:3],
    }


def extract_experience_years(text: str):
    """Return detected full-time work experience in integer years, or 'Not detected'."""
    return extract_experience_details(text)["years"]


def extract_projects(text: str, limit: int = 5) -> list[str]:
    """Extract short evidence lines from a clearly labeled projects section."""
    if not isinstance(text, str):
        raise TypeError("Resume text must be a string.")
    if limit < 1:
        raise ValueError("limit must be at least 1.")

    lines = text.splitlines()
    in_projects = False
    projects = []
    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        heading = re.sub(r"[\s:|—–-]+$", "", line.lower()).strip()
        heading = re.sub(r"\s+", " ", heading)
        if heading in PROJECT_SECTION_HEADINGS:
            in_projects = True
            continue
        if in_projects and heading in PROJECT_SECTION_ENDINGS:
            break
        if not in_projects:
            continue

        evidence = re.sub(r"^(?:[•●▪*\-]+|\d+[.)])\s*", "", line).strip()
        if not evidence or evidence.lower() in PROJECT_SECTION_HEADINGS:
            continue
        evidence = re.sub(r"\s+", " ", evidence)
        if evidence not in projects:
            projects.append(evidence[:240])
        if len(projects) >= limit:
            break
    return projects
