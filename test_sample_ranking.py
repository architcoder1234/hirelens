"""Evaluation check using the project's three bundled sample resumes."""

import unittest
from pathlib import Path

import extractor
from candidate_scoring import score_candidate
from jd_analyzer import analyze_job_description


class SampleRankingTests(unittest.TestCase):
    def test_sample_ranking_is_deterministic_and_job_related(self):
        job_text = (
            "Python backend developer with at least 3 years experience. B.Tech. "
            "Required: Python, Django, REST API, PostgreSQL, Docker, Git, AWS."
        )
        job = analyze_job_description(job_text)
        results = []
        for path in sorted(Path("sample_resumes").glob("*.txt")):
            resume = path.read_text(encoding="utf-8")
            candidate = {
                "skills": extractor.extract_skills(resume),
                "education": extractor.extract_education(resume),
                "experience_years": extractor.extract_experience_years(resume),
                "text": resume,
            }
            results.append((path.name, score_candidate({**job, "text": job_text}, candidate)["score"]))

        ranked = sorted(results, key=lambda item: item[1], reverse=True)
        self.assertEqual([name for name, _ in ranked], ["candidate_1.txt", "candidate_3.txt", "candidate_2.txt"])
        self.assertTrue(all(score is not None for _, score in ranked))


if __name__ == "__main__":
    unittest.main(verbosity=2)
