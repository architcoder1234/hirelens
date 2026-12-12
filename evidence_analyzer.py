"""Maps JD requirements to actual resume lines, plus skill gaps, resume quality, and interview prompts."""
# TODO: maybe pull _ADJACENT_SKILLS from a config file later instead of hardcoding here

from __future__ import annotations

import re

import extractor
from semantic_similarity import SYNONYM_GROUPS


_SECTION_HEADERS = {
    "summary": {"summary", "professional summary", "profile", "objective", "about"},
    "skills": {"skills", "technical skills", "core competencies", "technologies"},
    "experience": {"experience", "work experience", "employment", "professional experience"},
    "projects": extractor.PROJECT_SECTION_HEADINGS,
    "education": {"education", "academic background", "qualifications"},
}

_ADJACENT_SKILLS = {
    "django": {"flask", "fastapi", "python"},
    "flask": {"django", "fastapi", "python"},
    "fastapi": {"django", "flask", "python"},
    "postgresql": {"mysql", "sql", "mongodb"},
    "mysql": {"postgresql", "sql"},
    "aws": {"azure", "gcp", "docker"},
    "azure": {"aws", "gcp"},
    "gcp": {"aws", "azure"},
    "pytorch": {"tensorflow", "scikit-learn", "machine learning"},
    "tensorflow": {"pytorch", "scikit-learn", "machine learning"},
    "react": {"angular", "vue", "next.js", "javascript"},
    "kubernetes": {"docker", "ci/cd"},
}


def _detect_section(line: str, current: str) -> tuple[str, bool]:
    cleaned = re.sub(r"[\s:|—–-]+$", "", line.lower()).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    for section_name, headers in _SECTION_HEADERS.items():
        if cleaned in headers:
            return section_name, True
    return current, False


def _line_sections(resume_text: str) -> list[tuple[str, str]]:
    """Return [(section_name, line_text), ...] for non-empty resume lines."""
    current = "general"
    output = []
    for raw in resume_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        new_section, is_header = _detect_section(line, current)
        current = new_section
        if not is_header:
            output.append((current, line))
    return output


def extract_requirement_evidence(resume_text: str, job: dict) -> list[dict]:
    """Map each JD requirement to resume excerpts, section, match category, and reason."""
    if not isinstance(resume_text, str):
        raise TypeError("resume_text must be a string.")
    if not isinstance(job, dict):
        raise TypeError("job must be a dict.")
    lines_with_sec = _line_sections(resume_text)
    cand_skills = extractor.extract_skills(resume_text)
    rows: list[dict] = []

    alias_lookup: dict[str, list[str]] = {}
    for alias, canonical in extractor.SKILL_ALIASES.items():
        alias_lookup.setdefault(canonical, []).append(alias)
    for canonical, terms in SYNONYM_GROUPS.items():
        canon_clean = canonical.replace("_", " ")
        for term in terms:
            if term != canon_clean:
                alias_lookup.setdefault(canon_clean, []).append(term)

    for skill in job.get("skills") or []:
        # Collect all matching lines: (priority, section, line, method, matched_term, is_semantic)
        candidates_found: list[tuple[int, str, str, str, str, bool]] = []
        for sec, line in lines_with_sec:
            lower = line.lower()
            right = r"(?![a-zA-Z0-9+#])" if skill == "c" else r"(?![a-zA-Z0-9])"
            if re.search(r"(?<![a-zA-Z0-9])" + re.escape(skill) + right, lower):
                priority = 0 if sec in {"experience", "projects"} else 1
                candidates_found.append((priority, sec, line, "exact", skill, False))
                continue
            for alias in alias_lookup.get(skill, []):
                if re.search(r"(?<![a-zA-Z0-9])" + re.escape(alias) + r"(?![a-zA-Z0-9])", lower):
                    priority = 0 if sec in {"experience", "projects"} else 1
                    candidates_found.append((priority, sec, line, f"semantic/alias ({alias})", alias, True))
                    break

        excerpts: list[dict] = []
        if candidates_found:
            candidates_found.sort(key=lambda item: item[0])
            for _, sec, line, method, term, _ in candidates_found[:5]:
                excerpts.append({"section": sec, "line": line, "method": method, "term": term})

            priority, matched_sec, matched_line, method, _, is_semantic = candidates_found[0]
            if priority == 0:
                status = "Semantic Match" if is_semantic else "Exact Match"
                confidence = "High (in project/work context)"
                why = f"Found in {matched_sec} section via {method}."
            else:
                status = "Uncertain Match"
                confidence = "Low-Medium (skills/header only)"
                why = f"Listed in {matched_sec} without project or work sentence context."
        else:
            adjacent = sorted(_ADJACENT_SKILLS.get(skill, set()) & cand_skills)
            if adjacent:
                adj_term = adjacent[0]
                adj_line = next(
                    (line for _, line in lines_with_sec if re.search(rf"(?<!\w){re.escape(adj_term)}(?!\w)", line.lower())),
                    adj_term,
                )
                status = "Partial Match"
                matched_sec = "adjacent"
                matched_line = adj_line
                method = f"adjacent skill ({adj_term})"
                confidence = "Partial (transferable skill)"
                why = f"'{skill}' not found, but related skill '{adj_term}' is present."
                excerpts.append({"section": "adjacent", "line": adj_line, "method": method, "term": adj_term})
            else:
                status = "Not Detected"
                matched_sec = "—"
                matched_line = None
                method = "—"
                confidence = "—"
                why = "Not found in extracted resume text."

        rows.append({
            "Requirement": skill,
            "Type": "Skill",
            "Status": status,
            "Section": matched_sec,
            "Method": method,
            "Confidence": confidence,
            "Evidence": (matched_line[:160] if matched_line else "—"),
            "Why": why,
            "Excerpts": excerpts,
        })

    if job.get("education_requirements"):
        edu_details = extractor.extract_education_details(resume_text)
        edu_lines = [line for sec, line in lines_with_sec if sec == "education"]
        if edu_details["degrees"]:
            rows.append({
                "Requirement": ", ".join(job["education_requirements"]),
                "Type": "Education",
                "Status": "Matched",
                "Section": "education" if edu_lines else "general",
                "Method": "degree pattern",
                "Confidence": "High",
                "Evidence": edu_lines[0][:160] if edu_lines else ", ".join(edu_details["degrees"]),
                "Why": f"Detected degree(s): {', '.join(edu_details['degrees'])}.",
            })
        else:
            rows.append({
                "Requirement": ", ".join(job["education_requirements"]),
                "Type": "Education",
                "Status": "Not detected",
                "Section": "—",
                "Method": "—",
                "Confidence": "—",
                "Evidence": "—",
                "Why": "No matching degree term found in text.",
            })

    if job.get("minimum_experience_years") is not None:
        exp_details = extractor.extract_experience_details(resume_text)
        if isinstance(exp_details["years"], int):
            rows.append({
                "Requirement": f"{job['minimum_experience_years']}+ years",
                "Type": "Experience",
                "Status": "Matched" if exp_details["years"] >= job["minimum_experience_years"] else "Partial",
                "Section": "experience",
                "Method": "duration / date-range",
                "Confidence": "Medium",
                "Evidence": exp_details["evidence"][0][:160] if exp_details["evidence"] else f"{exp_details['years']} years",
                "Why": f"Estimated {exp_details['years']} year(s) from work history.",
            })
        else:
            rows.append({
                "Requirement": f"{job['minimum_experience_years']}+ years",
                "Type": "Experience",
                "Status": "Not detected",
                "Section": "—",
                "Method": "—",
                "Confidence": "—",
                "Evidence": "—",
                "Why": "No full-time work duration detected.",
            })

    return rows


def analyze_skill_gaps(job: dict, candidate: dict, resume_text: str) -> dict:
    """Identify matched skills, partial/adjacent skills, missing skills, and interview focus."""
    evidence_rows = extract_requirement_evidence(resume_text, job)
    skill_rows = [r for r in evidence_rows if r["Type"] == "Skill"]
    cand_skills = set(candidate.get("skills") or [])

    found_in_context = [r["Requirement"] for r in skill_rows if r["Status"] in {"Exact Match", "Semantic Match"}]
    keyword_only = [r["Requirement"] for r in skill_rows if r["Status"] == "Uncertain Match"]
    partial_adj = [f"{r['Requirement']} ({r['Method']})" for r in skill_rows if r["Status"] == "Partial Match"]
    missing = [r["Requirement"] for r in skill_rows if r["Status"] == "Not Detected"]

    focus = []
    if keyword_only:
        focus.append(f"Verify practical depth in: {', '.join(keyword_only)} (listed without project context).")
    if partial_adj:
        focus.append(f"Check transferability for: {'; '.join(partial_adj)}.")
    if missing:
        focus.append(f"Assess familiarity or willingness to learn: {', '.join(missing[:5])}.")

    return {
        "found_in_context": found_in_context,
        "partial_or_keyword_only": keyword_only + partial_adj,
        "missing_skills": missing,
        "interview_focus": focus,
    }


def analyze_resume_quality(resume_text: str) -> dict:
    """Evaluate resume structure and clarity separately from candidate suitability."""
    if not isinstance(resume_text, str):
        raise TypeError("resume_text must be a string.")

    lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
    sections_present = set()
    for line in lines:
        sec, is_hdr = _detect_section(line, "general")
        if is_hdr:
            sections_present.add(sec)

    issues: list[str] = []
    strengths: list[str] = []
    score = 100

    expected_sections = {"skills", "education", "experience", "projects"}
    missing_sections = sorted(expected_sections - sections_present)
    if missing_sections:
        issues.append(f"Missing standard section headings: {', '.join(missing_sections)}.")
        score -= min(30, 8 * len(missing_sections))
    else:
        strengths.append("Includes clear Skills, Education, Experience, and Projects headings.")

    if len(resume_text.strip()) < 200 or len(lines) < 5:
        issues.append("Very brief or sparsely formatted text; consider adding clearer bullet points.")
        score -= 20

    has_metrics = bool(re.search(r"\b\d+(?:\.\d+)?%|\b\d+\+\s*(?:users|requests|clients|projects|ms)\b", resume_text.lower()))
    if has_metrics:
        strengths.append("Contains measurable outcomes or quantitative metrics.")
    else:
        issues.append("Lacks measurable achievements (numbers, percentages, or scale metrics).")
        score -= 15

    projects = extractor.extract_projects(resume_text)
    if projects and any(len(p) < 35 for p in projects):
        issues.append("One or more project descriptions are very short; describe the problem, tools, and outcome.")
        score -= 10
    elif projects:
        strengths.append("Project section includes descriptive entries.")

    weak_phrases = re.findall(r"\b(?:responsible for|worked on|helped with|assisted in)\b", resume_text.lower())
    if weak_phrases:
        issues.append("Uses passive phrasing ('worked on' / 'responsible for'); prefer strong action verbs (Built, Designed, Implemented).")
        score -= 10

    return {
        "quality_score": max(0, min(100, score)),
        "issues": issues,
        "strengths": strengths,
        "note": "Resume quality reflects formatting and clarity only, not candidate suitability.",
    }


def generate_interview_questions(job: dict, candidate: dict, resume_text: str) -> dict[str, list[str]]:
    """Generate role-specific interview questions grounded in JD requirements and resume evidence."""
    jd_skills = list(job.get("skills") or [])
    cand_skills = set(candidate.get("skills") or [])
    matched = [s for s in jd_skills if s in cand_skills]
    missing = [s for s in jd_skills if s not in cand_skills]
    projects = candidate.get("projects") or extractor.extract_projects(resume_text)
    exp_years = candidate.get("experience_years")

    technical = [
        f"In {skill}, what trade-offs or common pitfalls have you encountered in production or coursework?"
        for skill in matched[:3]
    ]
    if not technical:
        technical.append("Walk through your core programming language and how you structure modular, testable code.")

    project_qs = [
        f"Regarding your project ('{proj[:80]}'), what was your specific contribution and how did you validate it?"
        for proj in projects[:2]
    ]
    if not project_qs:
        project_qs.append("Describe a technical project you built end-to-end, including architecture and debugging challenges.")

    experience_qs = []
    if isinstance(exp_years, int) and exp_years > 0:
        experience_qs.append(
            f"Over your ~{exp_years} year(s) of experience, tell us about a difficult bug or performance bottleneck you resolved."
        )
    else:
        experience_qs.append("Describe how you collaborate, use version control, and handle code reviews in team settings.")
    if job.get("minimum_experience_years"):
        experience_qs.append(
            f"This role asks for {job['minimum_experience_years']}+ years of experience. Which past responsibilities best prepare you for it?"
        )

    verification_qs = [
        f"'{skill}' was not clearly evidenced in your resume text—have you worked with it or a similar tool?"
        for skill in missing[:3]
    ]
    if not verification_qs:
        verification_qs.append("Which listed skill on your resume are you strongest in, and which are you currently improving?")

    return {
        "Technical": technical,
        "Project-based": project_qs,
        "Experience-based": experience_qs,
        "Skill verification": verification_qs,
    }
