"""Comprehensive tests for HireLens evidence matching, scoring transparency, blind mode, and DB."""

import tempfile
import unittest
from pathlib import Path

import blind_screening
import candidate_scoring
import evidence_analyzer
import screening_history
from jd_analyzer import analyze_job_description


class HireLensFeatureTests(unittest.TestCase):
    def test_evidence_distinguishes_exact_semantic_partial_uncertain_and_missing(self):
        resume = (
            "Skills\n"
            "Docker, Flask\n"
            "Projects\n"
            "Built a backend service using Python and Postgres.\n"
            "Experience\n"
            "Optimized Python queries for 10k+ daily requests.\n"
        )
        job = analyze_job_description("Looking for Python, PostgreSQL, Django, Docker, GraphQL.")
        rows = evidence_analyzer.extract_requirement_evidence(resume, job)
        by_req = {r["Requirement"]: r for r in rows if r["Type"] == "Skill"}

        self.assertEqual(by_req["python"]["Status"], "Exact Match")
        self.assertEqual(len(by_req["python"]["Excerpts"]), 2)
        self.assertEqual(by_req["postgresql"]["Status"], "Semantic Match")
        self.assertIn("postgres", by_req["postgresql"]["Method"])
        self.assertEqual(by_req["django"]["Status"], "Partial Match")
        self.assertEqual(by_req["docker"]["Status"], "Uncertain Match")
        self.assertEqual(by_req["graphql"]["Status"], "Not Detected")

    def test_invalid_inputs_raise_clear_errors(self):
        with self.assertRaises(TypeError):
            evidence_analyzer.extract_requirement_evidence(None, {"skills": ["python"]})  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            evidence_analyzer.extract_requirement_evidence("Python", "not a dict")  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            evidence_analyzer.analyze_resume_quality(123)  # type: ignore[arg-type]

    def test_formula_breakdown_weights_sum_to_one_on_missing_fields(self):
        job = analyze_job_description("Python, Docker")
        cand = {"skills": {"python"}, "education": "", "experience_years": None, "text": "Python"}
        res = candidate_scoring.score_candidate({**job, "text": "Python Docker"}, cand)
        self.assertIn("formula_breakdown", res)
        renorm_sum = sum(float(row["Renormalized Weight"].rstrip("%")) for row in res["formula_breakdown"])
        self.assertAlmostEqual(renorm_sum, 100.0, delta=0.5)

    def test_skill_gap_finds_adjacent_skills(self):
        job = analyze_job_description("Required: Python, Django, PostgreSQL.")
        cand = {"skills": {"python", "flask", "mysql"}}
        gaps = evidence_analyzer.analyze_skill_gaps(job, cand, "Experience\nUsed Python with Flask and MySQL.")
        self.assertIn("python", gaps["found_in_context"])
        self.assertTrue(any("django" in item for item in gaps["partial_or_keyword_only"]))

    def test_resume_quality_separate_from_suitability(self):
        weak = "Worked on stuff. Responsible for tasks."
        rq = evidence_analyzer.analyze_resume_quality(weak)
        self.assertLess(rq["quality_score"], 70)
        self.assertTrue(len(rq["issues"]) >= 3)

    def test_interview_questions_cover_all_four_categories(self):
        job = analyze_job_description("Python, Django, 2+ years experience.")
        cand = {"skills": {"python"}, "projects": ["Built an API"], "experience_years": 2}
        qs = evidence_analyzer.generate_interview_questions(job, cand, "Projects\nBuilt an API")
        self.assertEqual(set(qs.keys()), {"Technical", "Project-based", "Experience-based", "Skill verification"})
        self.assertTrue(all(len(v) >= 1 for v in qs.values()))

    def test_blind_screening_redacts_pii_and_preserves_inline_excerpts(self):
        raw = "Rahul Verma\nEmail: rahul@example.com\nPhone: +91 9876543210\nhttps://github.com/rahul\nPython developer"
        masked = blind_screening.redact_personal_info(raw)
        self.assertNotIn("Rahul Verma", masked)
        self.assertNotIn("rahul@example.com", masked)
        self.assertNotIn("9876543210", masked)
        self.assertIn("Python developer", masked)

        excerpt = "Built REST APIs (contact rahul@example.com) using Python."
        inline = blind_screening.redact_inline_pii(excerpt)
        self.assertIn("Built REST APIs", inline)
        self.assertNotIn("rahul@example.com", inline)

    def test_recruiter_feedback_sqlite_persistence_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "hist.sqlite3"
            with self.assertRaises(ValueError):
                screening_history.save_feedback("Candidate #1", "Invalid Decision", "Reason", db_path=db)
            with self.assertRaises(ValueError):
                screening_history.save_feedback("Candidate #1", "Good match", "   ", db_path=db)

            screening_history.save_feedback("Candidate #1", "Good match", "Strong backend projects", db_path=db)
            screening_history.save_feedback("Candidate #2", "Needs further review", "Missing Docker context", db_path=db)
            analytics = screening_history.feedback_analytics(db_path=db)
            self.assertEqual(analytics["total"], 2)
            self.assertEqual(analytics["Good match"], 1)
            self.assertEqual(analytics["Needs further review"], 1)

    def test_app_dashboard_preview_and_results_render(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file("app.py", default_timeout=20)
        at.run()
        self.assertFalse(at.exception)
        at.sidebar.radio[0].set_value("Dashboard").run()
        self.assertFalse(at.exception)
        preview_btns = [b for b in at.button if "Quick Preview" in b.label]
        self.assertTrue(preview_btns)
        preview_btns[0].click().run()
        self.assertFalse(at.exception)
        at.sidebar.radio[0].set_value("Candidate Results").run()
        self.assertFalse(at.exception)
        at.sidebar.radio[0].set_value("Compare Candidates").run()
        self.assertFalse(at.exception)


if __name__ == "__main__":
    unittest.main(verbosity=2)
