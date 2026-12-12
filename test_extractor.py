"""Repeatable checks for uploaded resume document extraction."""

import io
import unittest
from unittest.mock import patch

from docx import Document
from reportlab.pdfgen import canvas

from extractor import extract_projects, read_file


class Upload:
    def __init__(self, name, data):
        self.name = name
        self._data = data

    def getvalue(self):
        return self._data


class ResumeExtractionTests(unittest.TestCase):
    def test_extracts_projects_until_the_next_resume_section(self):
        text = (
            "Education\nB.Tech\nProjects:\n"
            "• Resume Matcher — Python and TF-IDF\n"
            "Built a ranking dashboard.\nSkills\nPython, SQL"
        )
        self.assertEqual(
            extract_projects(text),
            ["Resume Matcher — Python and TF-IDF", "Built a ranking dashboard."],
        )

    def test_does_not_guess_projects_without_a_projects_heading(self):
        self.assertEqual(extract_projects("Built a dashboard with Python."), [])

    def test_txt_extraction(self):
        self.assertEqual(read_file(Upload("resume.txt", b"Python engineer")), "Python engineer")

    def test_docx_paragraph_and_table_extraction(self):
        document = Document()
        document.add_paragraph("Python engineer")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "B.Tech"
        table.cell(0, 1).text = "3 years"
        stream = io.BytesIO()
        document.save(stream)
        text = read_file(Upload("resume.docx", stream.getvalue()))
        self.assertIn("Python engineer", text)
        self.assertIn("B.Tech | 3 years", text)

    def test_pdf_page_text_extraction(self):
        page = type("Page", (), {"extract_text": lambda self: "PDF resume text"})()
        pdf = type("PDF", (), {"pages": [page]})()
        with patch("extractor.pdfplumber.open") as open_pdf:
            open_pdf.return_value.__enter__.return_value = pdf
            self.assertEqual(read_file(Upload("resume.pdf", b"test-pdf")), "PDF resume text")

    def test_generated_pdf_text_extraction(self):
        stream = io.BytesIO()
        pdf = canvas.Canvas(stream)
        pdf.drawString(72, 720, "Python engineer with Django experience")
        pdf.save()
        text = read_file(Upload("generated.pdf", stream.getvalue()))
        self.assertIn("Python engineer", text)
        self.assertIn("Django", text)

    def test_rejects_unsupported_extension(self):
        with self.assertRaisesRegex(ValueError, "Unsupported file type"):
            read_file(Upload("resume.rtf", b"text"))

    def test_rejects_empty_upload(self):
        with self.assertRaisesRegex(ValueError, "is empty"):
            read_file(Upload("empty.txt", b""))

    def test_reports_invalid_docx(self):
        with self.assertRaisesRegex(ValueError, "valid Word document"):
            read_file(Upload("broken.docx", b"not a docx"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
