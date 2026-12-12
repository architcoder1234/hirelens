"""Checks for weighted candidate scores and missing-evidence behavior."""

import unittest

from candidate_scoring import ScoreWeights, score_candidate


class CandidateScoringTests(unittest.TestCase):
    def test_default_component_weights(self):
        weights = ScoreWeights()
        self.assertEqual(
            (weights.skills, weights.education, weights.experience, weights.semantic_similarity),
            (0.50, 0.20, 0.15, 0.15),
        )

    def test_score_renormalizes_available_components(self):
        result = score_candidate(
            {"skills": ["python", "sql"], "education_requirements": [], "minimum_experience_years": None},
            {"skills": ["python"], "education": [], "experience_years": None},
        )
        self.assertAlmostEqual(result["score"], 50.0)
        self.assertIsNone(result["components"]["education"])
        self.assertIsNone(result["components"]["experience"])
        self.assertIsNone(result["components"]["semantic_similarity"])

    def test_missing_education_and_experience_are_not_zero_scores(self):
        result = score_candidate(
            {"skills": [], "education_requirements": ["bachelor's degree"], "minimum_experience_years": 3},
            {"skills": [], "education": [], "experience_years": None},
        )
        self.assertIsNone(result["score"])
        self.assertIsNone(result["components"]["education"])
        self.assertIsNone(result["components"]["experience"])

    def test_detected_degree_and_experience(self):
        result = score_candidate(
            {"skills": [], "education_requirements": ["bachelor's degree"], "minimum_experience_years": 3},
            {"skills": [], "education": "b.tech", "experience_years": 2},
        )
        self.assertEqual(result["components"]["education"], 1.0)
        self.assertAlmostEqual(result["components"]["experience"], 2 / 3)

    def test_semantic_score_range_is_validated(self):
        with self.assertRaises(ValueError):
            score_candidate({}, {}, semantic_similarity=1.2)

    def test_invalid_weights_are_rejected(self):
        with self.assertRaises(ValueError):
            ScoreWeights(skills=-0.1)

    def test_custom_weights_change_the_candidate_score(self):
        result = score_candidate(
            {"skills": ["python", "django"]},
            {"skills": ["python"]},
            weights=ScoreWeights(skills=1, education=0, experience=0, semantic_similarity=0),
        )
        self.assertEqual(result["score"], 50.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
