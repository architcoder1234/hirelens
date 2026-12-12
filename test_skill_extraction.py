"""Checks for skill recognition, aliases, and boundary false positives."""

import unittest

from extractor import extract_skills


class SkillExtractionTests(unittest.TestCase):
    def test_finds_canonical_skills_case_insensitively(self):
        skills = extract_skills("PYTHON, Django, PostgreSQL, and AWS")
        self.assertTrue({"python", "django", "postgresql", "aws"}.issubset(skills))

    def test_maps_common_aliases_to_canonical_names(self):
        skills = extract_skills("NodeJS, sklearn, K8s, Postgres, REST APIs, CI CD")
        self.assertTrue({"node.js", "scikit-learn", "kubernetes", "postgresql", "rest api", "ci/cd"}.issubset(skills))

    def test_does_not_find_short_skills_inside_other_words(self):
        skills = extract_skills("I write code for your team and research reports.")
        self.assertNotIn("c", skills)
        self.assertNotIn("r", skills)

    def test_distinguishes_c_cpp_and_csharp(self):
        self.assertEqual(extract_skills("C++"), {"c++"})
        self.assertEqual(extract_skills("C#"), {"c#"})
        self.assertEqual(extract_skills("C language"), {"c"})

    def test_rejects_non_text(self):
        with self.assertRaises(TypeError):
            extract_skills(None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
