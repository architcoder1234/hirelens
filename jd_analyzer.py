"""Rule-based analysis of a job description's stated requirements."""

import re

import extractor


EDUCATION_TERMS = (
    "bachelor's degree", "bachelor’s degree", "bachelor degree", "bachelor",
    "b.tech", "btech", "bachelor of technology", "b.e.",
    "bachelor of engineering", "master's degree", "master’s degree",
    "master degree", "master", "m.tech", "mtech", "master of technology",
    "mba", "bca", "mca", "b.sc", "m.sc", "phd", "ph.d",
)

EXPERIENCE_PATTERNS = (
    r"(?:at least|minimum of|min\.?|minimum)\s+(\d+)\+?\s+(?:years|yrs)",
    r"(\d+)\+\s*(?:years|yrs)",
    r"(\d+)\s*(?:-|to)\s*\d+\s*(?:years|yrs)",
    r"(\d+)\s+(?:years|yrs)(?:\s+of)?\s+experience",
)


def analyze_job_description(text: str) -> dict:
    """Extract stated skills, education terms, and minimum experience.

    This uses curated vocabulary and simple patterns; it does not infer
    qualifications that the job description does not state.
    """
    if not isinstance(text, str):
        raise TypeError("Job description must be text.")
    normalized = text.strip()
    if not normalized:
        raise ValueError("Enter a job description before analysis.")

    lowered = normalized.lower()
    skills = sorted(extractor.extract_skills(normalized))
    edu_details = extractor.extract_education_details(normalized)
    education = sorted({term for term in EDUCATION_TERMS if term in lowered})

    minimum_experience = None
    for pattern in EXPERIENCE_PATTERNS:
        match = re.search(pattern, lowered)
        if match:
            minimum_experience = int(match.group(1))
            break

    return {
        "skills": skills,
        "education_requirements": education,
        "education_fields": edu_details["fields"],
        "minimum_experience_years": minimum_experience,
        "experience_requirement_stated": minimum_experience is not None,
        "education_requirement_stated": bool(education),
    }
