"""Low-resource, synonym-aware text similarity for resume matching.

This is a transparent domain lexicon plus TF-IDF cosine similarity, not a
pretrained language model or a general-purpose semantic embedding model.
"""

import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from nlp_preprocessing import preprocess_for_matching


SYNONYM_GROUPS = {
    "python": ("python", "py programming"),
    "software_engineer": ("software engineer", "software developer", "programmer", "application developer"),
    "backend": ("backend", "back end", "server side", "server-side"),
    "frontend": ("frontend", "front end", "client side", "client-side", "ui developer"),
    "machine_learning": ("machine learning", "ml"),
    "deep_learning": ("deep learning", "dl"),
    "computer_vision": ("computer vision", "cv"),
    "natural_language_processing": ("natural language processing", "nlp"),
    "postgresql": ("postgresql", "postgres", "postgre sql"),
    "kubernetes": ("kubernetes", "k8s"),
    "rest_api": ("rest api", "rest apis", "restful api", "restful apis"),
    "javascript": ("javascript", "js"),
    "typescript": ("typescript", "ts"),
    "quality_assurance": ("quality assurance", "qa", "software testing", "test engineering"),
}


def normalize_domain_terms(text: str) -> str:
    """Map known domain synonyms to stable tokens before vectorization."""
    if not isinstance(text, str):
        raise TypeError("Similarity input must be a string.")
    normalized = preprocess_for_matching(text)
    replacements = []
    for canonical, terms in SYNONYM_GROUPS.items():
        for term in terms:
            replacements.append((term, canonical))
    for term, canonical in sorted(replacements, key=lambda item: len(item[0]), reverse=True):
        pattern = r"(?<!\w)" + re.escape(term) + r"(?!\w)"
        normalized = re.sub(pattern, " " + canonical + " ", normalized)
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", normalized)).strip()


def domain_similarity(left_text: str, right_text: str) -> float:
    """Return cosine similarity after curated domain synonym normalization."""
    left = normalize_domain_terms(left_text)
    right = normalize_domain_terms(right_text)
    if not left or not right:
        return 0.0
    vectorizer = TfidfVectorizer(stop_words="english", token_pattern=r"(?u)\b\w+\b")
    try:
        vectors = vectorizer.fit_transform([left, right])
    except ValueError:
        return 0.0
    return float(cosine_similarity(vectors[0:1], vectors[1:2])[0][0])
