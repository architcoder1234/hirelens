"""TF-IDF and cosine text similarity plus skill-overlap scoring."""

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from nlp_preprocessing import preprocess_for_matching

# How much weight each component gets in the final score.
SIMILARITY_WEIGHT = 0.4
SKILL_WEIGHT = 0.6


def text_similarity(jd_text: str, resume_text: str) -> float:
    """Return cosine similarity between normalized TF-IDF text vectors.

    A value of 0 means no weighted term overlap; 1 means identical vectors.
    This lexical score does not understand synonyms or equivalent wording.
    """
    if not isinstance(jd_text, str) or not isinstance(resume_text, str):
        raise TypeError("Job description and resume text must be strings.")
    jd_text = preprocess_for_matching(jd_text)
    resume_text = preprocess_for_matching(resume_text)
    if not jd_text or not resume_text:
        return 0.0

    vectorizer = TfidfVectorizer(stop_words="english")
    try:
        tfidf = vectorizer.fit_transform([jd_text, resume_text])
    except ValueError:
        # happens if both texts are empty after stopword removal
        return 0.0
    sim = cosine_similarity(tfidf[0:1], tfidf[1:2])[0][0]
    return float(sim)


def skill_overlap_score(jd_skills: set, resume_skills: set) -> float:
    """Return matched required skills divided by detected JD skills."""
    if not jd_skills:
        return 0.0
    overlap = jd_skills & resume_skills
    return len(overlap) / len(jd_skills)


def combined_score(sim_score: float, skill_score: float) -> float:
    return SIMILARITY_WEIGHT * sim_score + SKILL_WEIGHT * skill_score
