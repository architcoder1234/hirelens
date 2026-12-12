import unittest

from semantic_similarity import domain_similarity, normalize_domain_terms


class DomainSimilarityTests(unittest.TestCase):
    def test_aliases_normalize(self):
        self.assertEqual(normalize_domain_terms("K8s and Postgres"), "kubernetes and postgresql")

    def test_synonyms_rank_above_unrelated_text(self):
        jd = "Backend software engineer with PostgreSQL experience"
        paraphrase = "Server-side software developer using Postgres"
        unrelated = "Pastry chef specializing in French desserts"
        self.assertGreater(domain_similarity(jd, paraphrase), domain_similarity(jd, unrelated))

    def test_abbreviations_overlap(self):
        self.assertGreater(domain_similarity("ML and NLP", "machine learning and natural language processing"), 0.0)

    def test_empty_and_invalid_input(self):
        self.assertEqual(domain_similarity("", "Python"), 0.0)
        with self.assertRaises(TypeError):
            domain_similarity(None, "Python")


if __name__ == "__main__":
    unittest.main(verbosity=2)
