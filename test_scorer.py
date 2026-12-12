"""Tests for TF-IDF/cosine similarity and skill overlap."""

import unittest

from scorer import skill_overlap_score, text_similarity


class ScorerTests(unittest.TestCase):
    def test_identical_text_has_similarity_one(self):
        self.assertAlmostEqual(text_similarity("Python developer", "Python developer"), 1.0)

    def test_related_text_scores_above_unrelated_text(self):
        jd = "Python developer with Django and PostgreSQL experience"
        related = "Django backend developer using Python and PostgreSQL"
        unrelated = "Pastry chef specializing in French desserts"
        self.assertGreater(text_similarity(jd, related), text_similarity(jd, unrelated))

    def test_empty_or_stopword_only_text_returns_zero(self):
        self.assertEqual(text_similarity("", "Python developer"), 0.0)
        self.assertEqual(text_similarity("the and or", "a an the"), 0.0)

    def test_contact_details_do_not_drive_similarity(self):
        self.assertAlmostEqual(
            text_similarity("Python jane@example.com", "Python other@example.com"),
            1.0,
        )

    def test_skill_overlap_ratio(self):
        self.assertAlmostEqual(
            skill_overlap_score({"python", "sql", "docker"}, {"python", "docker"}),
            2 / 3,
        )

    def test_no_detected_jd_skills_returns_zero(self):
        self.assertEqual(skill_overlap_score(set(), {"python"}), 0.0)

    def test_non_text_is_rejected(self):
        with self.assertRaises(TypeError):
            text_similarity(None, "Python")


if __name__ == "__main__":
    unittest.main(verbosity=2)
