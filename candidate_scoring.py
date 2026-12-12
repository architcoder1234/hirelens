"""Explainable, evidence-based candidate scoring for educational use."""

from dataclasses import dataclass
from semantic_similarity import domain_similarity


@dataclass(frozen=True)
class ScoreWeights:
    skills: float = 0.50
    education: float = 0.20
    experience: float = 0.15
    semantic_similarity: float = 0.15

    def __post_init__(self):
        values = (self.skills, self.education, self.experience, self.semantic_similarity)
        if any(value < 0 for value in values) or sum(values) <= 0:
            raise ValueError("Score weights must be non-negative and have a positive total.")


DEFAULT_WEIGHTS = ScoreWeights()

_TECH_FIELDS = {"computer science", "information technology", "software engineering", "data science", "artificial intelligence", "machine learning", "electronics", "electrical engineering"}


def _education_level(terms) -> int | None:
    text = " ".join(str(term).lower() for term in terms)
    if any(term in text for term in ("phd", "ph.d", "doctorate")):
        return 3
    if any(term in text for term in ("master", "m.tech", "mtech", "mba", "mca", "m.sc")):
        return 2
    if any(term in text for term in ("bachelor", "b.tech", "btech", "b.e.", "bca", "b.sc")):
        return 1
    return None


def score_candidate(
    job: dict,
    candidate: dict,
    *,
    semantic_similarity: float | None = None,
    weights: ScoreWeights = DEFAULT_WEIGHTS,
) -> dict:
    """Score observable evidence and leave unreported fields unassessed."""
    if semantic_similarity is None and job.get("text") and candidate.get("text"):
        semantic_similarity = domain_similarity(job["text"], candidate["text"])

    components: dict[str, float | None] = {
        "skills": None,
        "education": None,
        "experience": None,
        "semantic_similarity": None,
    }
    explanations: list[str] = []

    required_skills = set(job.get("skills") or [])
    candidate_skills = set(candidate.get("skills") or [])
    if required_skills:
        ratio = len(required_skills & candidate_skills) / len(required_skills)
        components["skills"] = ratio
        explanations.append(
            f"Skills: {len(required_skills & candidate_skills)}/{len(required_skills)} JD skills matched ({ratio:.0%})."
        )
    else:
        explanations.append("Skills: Not assessed (no JD skills detected).")

    required_education = job.get("education_requirements") or []
    candidate_education = candidate.get("education") or []
    if isinstance(required_education, str):
        required_education = [required_education]
    if isinstance(candidate_education, str):
        candidate_education = [candidate_education]
    required_level = _education_level(required_education)
    candidate_level = _education_level(candidate_education)
    if required_level is not None and candidate_level is not None:
        if candidate_level < required_level:
            components["education"] = 0.0
            explanations.append("Education: Detected degree is below the stated JD level.")
        else:
            jd_fields = set(job.get("education_fields") or [])
            cand_fields = set(candidate.get("education_fields") or [])
            # Avoid awarding full marks if JD specifies a technical field and candidate's detected field is unrelated.
            if jd_fields and cand_fields and not (jd_fields & cand_fields):
                if not (jd_fields & _TECH_FIELDS and cand_fields & _TECH_FIELDS):
                    components["education"] = 0.5
                    explanations.append("Education: Degree level met, but detected field differs from JD requirement (0.5).")
                else:
                    components["education"] = 1.0
                    explanations.append("Education: Meets stated degree level and related technical field.")
            else:
                components["education"] = 1.0
                explanations.append("Education: Meets or exceeds stated degree level.")
    else:
        explanations.append("Education: Not assessed (missing in JD or not detected in resume).")

    minimum_years = job.get("minimum_experience_years")
    candidate_years = candidate.get("experience_years")
    if isinstance(minimum_years, (int, float)) and minimum_years > 0 and isinstance(candidate_years, (int, float)):
        exp_ratio = min(float(candidate_years) / float(minimum_years), 1.0)
        components["experience"] = exp_ratio
        explanations.append(f"Experience: {candidate_years} yr(s) vs {minimum_years} yr(s) required ({exp_ratio:.0%}).")
    else:
        explanations.append("Experience: Not assessed (not stated in JD or not detected in resume).")

    if semantic_similarity is not None:
        if not 0.0 <= semantic_similarity <= 1.0:
            raise ValueError("semantic_similarity must be between 0 and 1.")
        components["semantic_similarity"] = float(semantic_similarity)
        explanations.append(f"Text similarity: {semantic_similarity:.0%} (TF-IDF with domain synonyms).")

    weight_map = {
        "skills": weights.skills,
        "education": weights.education,
        "experience": weights.experience,
        "semantic_similarity": weights.semantic_similarity,
    }
    available_weight = sum(weight_map[name] for name, value in components.items() if value is not None)
    score = (
        100 * sum(weight_map[name] * value for name, value in components.items() if value is not None) / available_weight
        if available_weight > 0 else None
    )
    formula_breakdown = []
    for name, value in components.items():
        if value is not None and available_weight > 0:
            renorm = weight_map[name] / available_weight
            formula_breakdown.append({
                "Component": name.replace("_", " ").title(),
                "Raw Score": round(value * 100, 1),
                "Configured Weight": f"{weight_map[name]:.0%}",
                "Renormalized Weight": f"{renorm:.1%}",
                "Contribution": round(renorm * value * 100, 1),
            })
        else:
            formula_breakdown.append({
                "Component": name.replace("_", " ").title(),
                "Raw Score": "Not assessed",
                "Configured Weight": f"{weight_map[name]:.0%}",
                "Renormalized Weight": "0.0%",
                "Contribution": 0.0,
            })

    return {
        "score": score,
        "components": components,
        "available_weight": available_weight,
        "weights_used": weight_map,
        "formula_breakdown": formula_breakdown,
        "matched_skills": sorted(required_skills & candidate_skills),
        "not_detected_skills": sorted(required_skills - candidate_skills),
        "explanations": explanations,
        "note": (
            "Heuristic Evidence Index summarizes observable text evidence and is not a probability of hiring success. "
            "‘Not detected’ does not prove a candidate lacks a qualification."
        ),
    }
