# HireLens — Technical Interview Q&A

## Beginner
1. **What problem does HireLens solve?**  
   It automates initial resume evidence extraction and comparison against a job description so recruiters can prioritize candidates consistently, while keeping humans responsible for final hiring decisions.
2. **Which file formats does HireLens support, and how are they read?**  
   Text-based PDFs (`pdfplumber`), Word documents including tables (`python-docx`), and UTF-8 `.txt` files. Scanned/image-only PDFs are rejected with a clear message explaining OCR is not enabled.
3. **What does "Not detected" mean?**  
   It means the parser did not find that skill or credential in the extracted text—not proof that the candidate lacks it.

## Intermediate
4. **How does the weighted scoring system handle missing education or experience?**  
   Missing components are left as `None` (unassessed) instead of `0`, and `candidate_scoring.py` renormalizes the final score across only the available component weights (`sum(weight * value) / available_weight`).
5. **How does `evidence_analyzer.py` distinguish a proven skill from a keyword-only mention?**  
   `extract_requirement_evidence()` tracks section headings (`Experience`, `Projects`, `Skills`, `Education`) and ranks matches inside `Experience`/`Projects` as `Matched` (High confidence), while matches only in a `Skills` list are labeled `Keyword only` (Medium confidence).
6. **Why is Resume Quality Feedback separate from Candidate Suitability?**  
   A strong engineer can have a poorly formatted resume. `analyze_resume_quality()` scores structure, measurable metrics, and action verbs separately so formatting issues do not unfairly lower the job-match score.

## Difficult
7. **How does HireLens prevent false-positive skill matches and unrelated degree over-scoring?**  
   `extractor.py` uses boundary-safe regex (`(?<![a-zA-Z0-9])` and special lookahead for `c` vs `c++`/`c#`) so `"go"` doesn't match `"django"` and `"java"` doesn't match `"javascript"`. `candidate_scoring.py` checks `education_fields` and awards `0.5` instead of `1.0` if a higher degree is in an unrelated field.
8. **What is Blind Screening Mode, and why does it matter?**  
   `blind_screening.py` hides candidate filenames (`Candidate #1`) and redacts the name header, emails, phones, and URLs from the text preview to reduce unconscious bias during initial review.
