"""Repeatable checks for job-description requirement extraction."""

import unittest

from jd_analyzer import analyze_job_description


class JobDescriptionAnalyzerTests(unittest.TestCase):
    def test_extracts_skills_education_and_plus_experience(self):
        result = analyze_job_description(
            "Python developer, 3+ years experience, bachelor's degree, Django and PostgreSQL"
        )
        self.assertEqual(result["minimum_experience_years"], 3)
        self.assertIn("python", result["skills"])
        self.assertIn("django", result["skills"])
        self.assertIn("postgresql", result["skills"])
        self.assertTrue(result["education_requirement_stated"])

    def test_extracts_range_as_lower_bound(self):
        result = analyze_job_description("At least 2-4 years of experience with SQL")
        self.assertEqual(result["minimum_experience_years"], 2)

    def test_reports_unspecified_requirements(self):
        result = analyze_job_description("Build useful products with a supportive team.")
        self.assertIsNone(result["minimum_experience_years"])
        self.assertFalse(result["experience_requirement_stated"])
        self.assertFalse(result["education_requirement_stated"])

    def test_rejects_blank_input(self):
        with self.assertRaisesRegex(ValueError, "Enter a job description"):
            analyze_job_description("  ")

    def test_rejects_non_text_input(self):
        with self.assertRaises(TypeError):
            analyze_job_description(None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
