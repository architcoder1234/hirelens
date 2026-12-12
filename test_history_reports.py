"""Persistence and report output checks."""

import csv
import io
import tempfile
import unittest
from pathlib import Path

from reports import csv_report, pdf_report
from screening_history import get_run_candidates, list_recent_runs, save_screening_run


class HistoryAndReportTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "history.sqlite3"

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_history_persists_derived_data_without_original_candidate_names(self):
        requirements = {"skills": ["python"], "education_requirements": [], "minimum_experience_years": None}
        results = [{
            "score": 90.0,
            "components": {"skills": 0.9, "education": None},
            "matched_skills": ["python"],
            "not_detected_skills": [],
            "raw_resume_text": "private resume contents",
            "filename": "Person Name Resume.docx",
        }]
        run_id = save_screening_run(requirements, results, self.db_path)
        recent = list_recent_runs(db_path=self.db_path)
        candidate = get_run_candidates(run_id, self.db_path)[0]
        self.assertEqual(recent[0]["candidate_count"], 1)
        self.assertEqual(candidate["candidate"], "Candidate 1")
        self.assertNotIn("Person Name", str(candidate))
        self.assertNotIn("private resume contents", str(candidate))

    def test_csv_export_contains_rows(self):
        content = csv_report([{"Candidate file": "candidate_1.txt", "Evidence score (%)": 81.2}]).decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(content)))
        self.assertEqual(rows[0]["Evidence score (%)"], "81.2")

    def test_pdf_export_has_pdf_signature(self):
        pdf = pdf_report({"skills": ["python"], "education_requirements": [], "minimum_experience_years": None}, [
            {"Candidate file": "candidate_1.txt", "Evidence score (%)": 75.0}
        ])
        self.assertTrue(pdf.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
