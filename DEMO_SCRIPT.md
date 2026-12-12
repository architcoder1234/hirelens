# HireLens — Live Demonstration Script

1. **Launch:** Run `python -m streamlit run app.py --server.port 8502` from `resume_screening/`.
2. **Upload & Screening:** Click **Load sample JD**, check **Include bundled sample resumes (3 candidates)**, and click **Analyze & Rank Resumes**.
3. **Blind Screening Toggle:** Toggle **Blind Screening Mode** in the sidebar to show how candidate filenames and contact info are masked (`Candidate #1`).
4. **Candidate Results & Details:** Open **Candidate Results** to show the ranked table and Plotly score chart, then open **Candidate Details** to show Evidence-Based Matching, Skill Gap Analysis, and Resume Quality Feedback.
5. **Compare Candidates (2–4):** Open **Compare Candidates**, select 2–3 candidates, and show the Plotly Radar chart + Strengths/Gaps.
6. **Interview Questions & Feedback:** Open **Interview Questions** for tailored Technical/Project/Experience/Verification questions, record a manual decision in **Candidate Details**, and view **Dashboard** / **Reports** (CSV & PDF).
