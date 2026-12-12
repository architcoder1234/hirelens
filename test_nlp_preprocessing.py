"""Repeatable checks for text preprocessing."""

import unittest

from nlp_preprocessing import preprocess_for_matching


class MatchingPreprocessingTests(unittest.TestCase):
    def test_lowercases_and_collapses_whitespace(self):
        self.assertEqual(preprocess_for_matching("  PYTHON   developer "), "python developer")

    def test_preserves_technical_terms(self):
        result = preprocess_for_matching("C++, Node.js, CI/CD and .NET")
        for term in ("c++", "node.js", "ci/cd", ".net"):
            self.assertIn(term, result)

    def test_removes_contact_strings(self):
        result = preprocess_for_matching("Python jane@example.com https://example.com +1 (555) 123-4567")
        self.assertNotIn("jane@example.com", result)
        self.assertNotIn("https://example.com", result)
        self.assertNotIn("123-4567", result)
        self.assertIn("python", result)

    def test_empty_input(self):
        self.assertEqual(preprocess_for_matching("  "), "")

    def test_rejects_non_text(self):
        with self.assertRaises(TypeError):
            preprocess_for_matching(None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
