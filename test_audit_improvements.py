"""Edge-case tests for skill extraction, education/experience parsing, and scoring."""

import unittest
from types import SimpleNamespace

import extractor
from candidate_scoring import score_candidate
from jd_analyzer import analyze_job_description


class ResumeAuditTests(unittest.TestCase):
    def test_avoids_false_positive_skills_inside_words(self):
        skills = extractor.extract_skills("Experienced in Django algorithms and JavaScript.")
        self.assertIn("django", skills)
        self.assertIn("algorithms", skills)
        self.assertIn("javascript", skills)
        self.assertNotIn("go", skills)
        self.assertNotIn("java", skills)
        self.assertNotIn("c", skills)

    def test_modern_skills_and_aliases(self):
        skills = extractor.extract_skills("Built apps with NextJS, Golang, HuggingFace, and k8s.")
        self.assertEqual(skills, {"next.js", "go", "hugging face", "kubernetes"})

    def test_education_details_and_unrelated_higher_degree(self):
        resume_text = "Ph.D in History\nDelhi University, 2021"
        details = extractor.extract_education_details(resume_text)
        self.assertIn("ph.d", details["degrees"])
        self.assertIn("history", details["fields"])
        self.assertIn("2021", details["years"])

        job = analyze_job_description("Looking for B.Tech in Computer Science with Python.")
        scored = score_candidate(
            {**job, "text": "B.Tech Computer Science Python"},
            {"skills": {"python"}, "education": "ph.d", "education_fields": ["history"], "experience_years": None, "text": resume_text},
        )
        self.assertEqual(scored["components"]["education"], 0.5)

    def test_experience_ignores_degree_and_internships_and_parses_ranges(self):
        text = (
            "Education: 4 years B.Tech in Computer Science\n"
            "Software Engineering Intern for 1 year\n"
            "Software Developer, Jan 2021 - Jan 2024\n"
            "100 years of excellence company motto"
        )
        details = extractor.extract_experience_details(text)
        self.assertEqual(details["years"], 3)
        self.assertTrue(len(details["internships"]) == 1)

    def test_experience_years_and_months(self):
        details = extractor.extract_experience_details("Worked 2 years and 6 months as backend engineer.")
        self.assertEqual(details["years"], 2)

    def test_malformed_pdf_and_empty_txt_raise_clear_errors(self):
        bad_pdf = SimpleNamespace(name="broken.pdf", getvalue=lambda: b"%PDF-1.4-corrupt")
        with self.assertRaises(ValueError):
            extractor.read_file(bad_pdf)

        empty_txt = SimpleNamespace(name="blank.txt", getvalue=lambda: b"   \n ")
        with self.assertRaises(ValueError):
            extractor.read_file(empty_txt)

    def test_jd_with_no_detected_requirements_handles_cleanly(self):
        job = analyze_job_description("Looking for a motivated team player to join our office.")
        self.assertEqual(job["skills"], [])
        self.assertEqual(job["education_requirements"], [])
        self.assertIsNone(job["minimum_experience_years"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
