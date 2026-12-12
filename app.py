"""HireLens — Explainable Resume Screening & Recruitment Analytics Dashboard."""

from __future__ import annotations

import hashlib
import html
import re
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import blind_screening
import evidence_analyzer
import extractor
from candidate_scoring import DEFAULT_WEIGHTS, ScoreWeights, score_candidate
from jd_analyzer import analyze_job_description
from reports import csv_report, pdf_report
from screening_history import (
    feedback_analytics,
    get_run_candidates,
    list_feedback,
    list_recent_runs,
    save_feedback,
    save_screening_run,
)


SAMPLE_JOB_DESCRIPTION = (
    "We are hiring a Python Backend Developer with at least 2 years of experience "
    "and a B.Tech or Bachelor's degree in Computer Science or a related field.\n\n"
    "Required skills: Python, Django or FastAPI, REST API, PostgreSQL, Docker, Git, AWS.\n"
    "Nice to have: SQL, Linux, unit testing, CI/CD."
)
SAMPLE_RESUMES_DIR = Path(__file__).resolve().parent / "sample_resumes"

st.set_page_config(page_title="HireLens — Resume Screening", page_icon="📄", layout="wide")

CUSTOM_CSS = """
<style>
#MainMenu, footer, header[data-testid="stHeader"] { visibility: hidden; }
.stApp { background: #0B1120; }
.block-container { padding-top: 1.4rem; padding-bottom: 2.5rem; }
.hero-box {
    background: #111827;
    border: 1px solid #1E293B;
    border-left: 4px solid #F59E0B;
    border-radius: 10px;
    padding: 1.1rem 1.4rem;
    margin-bottom: 1.2rem;
}
.hero-title { font-size: 1.6rem; font-weight: 700; color: #F8FAFC; margin: 0 0 0.2rem 0; }
.hero-sub { font-size: 0.92rem; color: #94A3B8; margin: 0; }
.result-card {
    background: #111827;
    border: 1px solid #1E293B;
    border-radius: 10px;
    padding: 0.9rem 1.1rem;
    margin-bottom: 0.65rem;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.35);
    transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}
.result-card:hover {
    transform: translateY(-2px);
    border-color: rgba(245, 158, 11, 0.65);
    box-shadow: 0 10px 24px rgba(245, 158, 11, 0.14);
}
.chip {
    display: inline-block;
    padding: 0.18rem 0.55rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    margin: 0.12rem 0.25rem 0.12rem 0;
}
.chip-teal { background: rgba(245, 158, 11, 0.18); color: #FBBF24; }
.chip-green { background: rgba(34, 197, 94, 0.16); color: #4ADE80; }
.chip-amber { background: rgba(245, 158, 11, 0.16); color: #FBBF24; }
.chip-red { background: rgba(239, 68, 68, 0.16); color: #F87171; }
.chip-slate { background: rgba(148, 163, 184, 0.14); color: #CBD5E1; }
.resume-preview {
    background: #0F172A;
    border: 1px solid #1E293B;
    border-radius: 8px;
    padding: 0.85rem 1rem;
    font-size: 0.85rem;
    line-height: 1.55;
    color: #CBD5E1;
    max-height: 240px;
    overflow-y: auto;
    white-space: pre-wrap;
}
.hl-skill { background: rgba(245, 158, 11, 0.25); color: #FDE68A; padding: 1px 5px; border-radius: 4px; font-weight: 600; }
div[data-testid="stMetric"] {
    background: #111827;
    border: 1px solid #1E293B;
    border-radius: 10px;
    padding: 0.7rem 0.95rem;
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


class _SampleUpload:
    def __init__(self, path: Path) -> None:
        self.name = path.name
        self._bytes = path.read_bytes()

    def getvalue(self) -> bytes:
        return self._bytes

    def read(self) -> bytes:
        return self._bytes


def _skill_pills(skills: list[str], css_class: str) -> str:
    if not skills:
        return "<span class='chip chip-slate'>None</span>"
    return "".join(f"<span class='chip {css_class}'>{html.escape(s)}</span>" for s in skills)


def _highlight_resume_text(text: str, skills: list[str]) -> str:
    escaped = html.escape(text[:2500])
    for skill in sorted(skills, key=len, reverse=True):
        pattern = re.compile(rf"(?<!\w)({re.escape(html.escape(skill))})(?!\w)", re.IGNORECASE)
        escaped = pattern.sub(r"<span class='hl-skill'>\1</span>", escaped)
    return escaped


def _build_ranking_chart(chart_df: pd.DataFrame) -> go.Figure:
    ordered = chart_df.sort_values("Evidence score (%)", ascending=True)
    fig = go.Figure(
        go.Bar(
            x=ordered["Evidence score (%)"],
            y=ordered["Candidate"],
            orientation="h",
            text=[f"{v:.1f}%" for v in ordered["Evidence score (%)"]],
            textposition="auto",
            marker=dict(color="#F59E0B"),
        )
    )
    fig.update_layout(
        height=max(240, 52 * len(ordered)),
        margin=dict(l=10, r=20, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15, 23, 42, 0.55)",
        font=dict(color="#CBD5E1"),
        xaxis=dict(range=[0, 105], title="Evidence Score (%)", gridcolor="rgba(148,163,184,0.15)"),
        yaxis=dict(title=""),
    )
    return fig


def _build_multi_radar(candidates: list[dict]) -> go.Figure:
    categories = ["Skills", "Education", "Experience", "Text Similarity", "Skills"]
    palette = ["#F59E0B", "#38BDF8", "#22C55E", "#A78BFA"]
    fig = go.Figure()
    for idx, c in enumerate(candidates):
        edu = (c["edu_component"] * 100.0) if c["edu_component"] is not None else 0.0
        exp = (c["exp_component"] * 100.0) if c["exp_component"] is not None else 0.0
        sk = float(c["skills_pct"] or 0.0)
        sm = float(c["sim_pct"] or 0.0)
        fig.add_trace(
            go.Scatterpolar(
                r=[sk, edu, exp, sm, sk],
                theta=categories,
                fill="toself",
                name=c["display_name"],
                line=dict(color=palette[idx % len(palette)], width=2),
            )
        )
    fig.update_layout(
        height=370,
        margin=dict(l=45, r=45, t=30, b=30),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#CBD5E1"),
        polar=dict(
            bgcolor="rgba(15, 23, 42, 0.55)",
            radialaxis=dict(visible=True, range=[0, 100], gridcolor="rgba(148,163,184,0.2)"),
            angularaxis=dict(gridcolor="rgba(148,163,184,0.2)"),
        ),
        legend=dict(orientation="h", yanchor="bottom", y=1.05, x=0.0),
    )
    return fig


def _build_skill_coverage_chart(details: list[dict], jd_skills: list[str]) -> go.Figure | None:
    """Heatmap showing which required JD skills each candidate matched."""
    if not details or not jd_skills:
        return None
    skills = jd_skills[:12]
    names = [d["display_name"] for d in details]
    z = [[1 if sk in d["matched_skills"] else 0 for sk in skills] for d in details]
    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=skills,
            y=names,
            colorscale=[[0, "#1E293B"], [1, "#F59E0B"]],
            showscale=False,
            hovertemplate="Candidate: %{y}<br>Skill: %{x}<br>Matched: %{z}<extra></extra>",
        )
    )
    fig.update_layout(
        height=max(220, 70 + len(names) * 42),
        margin=dict(l=10, r=10, t=15, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15, 23, 42, 0.55)",
        font=dict(color="#CBD5E1"),
    )
    return fig


def _execute_screening_batch(
    files: list,
    job_text: str,
    is_blind: bool,
    score_weights: ScoreWeights,
    weight_cfg: dict,
) -> tuple[dict | None, list[tuple[str, str]], list[str]]:
    """Parse resumes, compute weighted evidence scores, and save a run cleanly."""
    job = analyze_job_description(job_text)
    rows, detailed_profiles, history_results, errors, duplicate_notes = [], [], [], [], []
    seen_hashes: dict[str, str] = {}
    weight_summary = (
        f"Skills {weight_cfg['skills']}% · Education {weight_cfg['education']}% · "
        f"Experience {weight_cfg['experience']}% · Text similarity {weight_cfg['similarity']}%"
    )

    for idx, uploaded_file in enumerate(files, start=1):
        try:
            raw_bytes = uploaded_file.getvalue() if hasattr(uploaded_file, "getvalue") else uploaded_file.read()
            digest = hashlib.sha256(raw_bytes).hexdigest()
            if digest in seen_hashes:
                duplicate_notes.append(f"{uploaded_file.name} matches {seen_hashes[digest]}.")
            else:
                seen_hashes[digest] = uploaded_file.name

            resume_text = extractor.read_file(uploaded_file)
            edu_details = extractor.extract_education_details(resume_text)
            exp_details = extractor.extract_experience_details(resume_text)
            profile = {
                "skills": extractor.extract_skills(resume_text),
                "education": extractor.extract_education(resume_text),
                "education_fields": edu_details["fields"],
                "experience_years": exp_details["years"] if isinstance(exp_details["years"], int) else None,
                "projects": extractor.extract_projects(resume_text),
                "text": resume_text,
            }

            scored = score_candidate({**job, "text": job_text}, profile, weights=score_weights)
            history_results.append(scored)

            score_val = round(scored["score"], 1) if scored["score"] is not None else None
            skills_pct = round(scored["components"]["skills"] * 100, 1) if scored["components"]["skills"] is not None else None
            sim_pct = round(scored["components"]["semantic_similarity"] * 100, 1) if scored["components"]["semantic_similarity"] is not None else None
            edu_comp = scored["components"]["education"]
            exp_comp = scored["components"]["experience"]

            edu_label = (
                "Meets stated level" if edu_comp == 1
                else "Meets level (different field)" if edu_comp == 0.5
                else "Below stated level" if edu_comp == 0
                else "Not detected"
            )
            exp_label = f"{profile['experience_years']} years" if profile["experience_years"] is not None else "Not detected"

            rows.append({
                "Candidate file": uploaded_file.name,
                "Anonymous label": f"Candidate #{idx}",
                "Evidence score (%)": score_val,
                "Skills evidence (%)": skills_pct if skills_pct is not None else "Not assessed",
                "Education evidence": edu_label,
                "Experience evidence": exp_label,
                "Projects detected": " · ".join(profile["projects"]) or "Not detected",
                "Scoring weights": weight_summary,
                "Matched skills": ", ".join(scored["matched_skills"]) or "—",
                "Not detected in text": ", ".join(scored["not_detected_skills"]) or "—",
                "Text similarity (%)": sim_pct if sim_pct is not None else "Not assessed",
            })
            detailed_profiles.append({
                "file_name": uploaded_file.name,
                "anon_name": f"Candidate #{idx}",
                "display_name": blind_screening.display_candidate_name(uploaded_file.name, idx, is_blind),
                "score": score_val,
                "skills_pct": skills_pct,
                "sim_pct": sim_pct,
                "edu_component": edu_comp,
                "exp_component": exp_comp,
                "edu_label": edu_label,
                "exp_label": exp_label,
                "matched_skills": scored["matched_skills"],
                "missing_skills": scored["not_detected_skills"],
                "projects": profile["projects"],
                "edu_details": edu_details,
                "exp_evidence": exp_details["evidence"],
                "explanations": scored.get("explanations", []),
                "formula_breakdown": scored.get("formula_breakdown", []),
                "evidence_rows": evidence_analyzer.extract_requirement_evidence(resume_text, job),
                "skill_gaps": evidence_analyzer.analyze_skill_gaps(job, profile, resume_text),
                "resume_quality": evidence_analyzer.analyze_resume_quality(resume_text),
                "interview_questions": evidence_analyzer.generate_interview_questions(job, profile, resume_text),
                "raw_text": resume_text,
            })
        except (ValueError, TypeError) as error:
            errors.append((uploaded_file.name, str(error)))

    if not rows:
        return None, errors, duplicate_notes

    run_id = save_screening_run(
        {
            "skills": job["skills"],
            "education_requirements": job["education_requirements"],
            "minimum_experience_years": job["minimum_experience_years"],
        },
        history_results,
    )
    sorted_details = sorted(
        detailed_profiles,
        key=lambda item: item["score"] if item["score"] is not None else -1,
        reverse=True,
    )
    return {
        "run_id": run_id,
        "job": job,
        "rows": rows,
        "details": sorted_details,
        "weight_summary": rows[0]["Scoring weights"],
    }, errors, duplicate_notes


def _run_sample_preview(is_blind: bool, score_weights: ScoreWeights, weight_cfg: dict) -> bool:
    sample_files = [_SampleUpload(p) for p in sorted(SAMPLE_RESUMES_DIR.glob("*.txt"))]
    if not sample_files:
        return False
    batch, _, _ = _execute_screening_batch(sample_files, SAMPLE_JOB_DESCRIPTION, is_blind, score_weights, weight_cfg)
    if batch:
        st.session_state.jd_input = SAMPLE_JOB_DESCRIPTION
        st.session_state.latest_screening = batch
        return True
    return False


# Session state defaults
if "jd_input" not in st.session_state:
    st.session_state.jd_input = ""
if "latest_screening" not in st.session_state:
    st.session_state.latest_screening = None
if "blind_mode" not in st.session_state:
    st.session_state.blind_mode = False
if "weights_cfg" not in st.session_state:
    st.session_state.weights_cfg = {
        "skills": int(DEFAULT_WEIGHTS.skills * 100),
        "education": int(DEFAULT_WEIGHTS.education * 100),
        "experience": int(DEFAULT_WEIGHTS.experience * 100),
        "similarity": int(DEFAULT_WEIGHTS.semantic_similarity * 100),
        "top_n": 10,
    }

NAV_PAGES = [
    "Dashboard",
    "Upload & Screening",
    "Candidate Results",
    "Candidate Details",
    "Compare Candidates",
    "Interview Questions",
    "Reports",
    "Screening History",
    "Settings",
]

with st.sidebar:
    st.markdown("### HireLens")
    page = st.radio("Navigation", NAV_PAGES, index=1, label_visibility="collapsed")
    st.divider()
    st.session_state.blind_mode = st.toggle(
        "Blind Screening Mode",
        value=st.session_state.blind_mode,
        help="Hides candidate names, filenames, emails, and phone numbers during initial review.",
    )
    wcfg = st.session_state.weights_cfg
    st.caption(
        f"Active weights: Skills {wcfg['skills']}% · Edu {wcfg['education']}% · "
        f"Exp {wcfg['experience']}% · Sim {wcfg['similarity']}%"
    )

weights = ScoreWeights(
    skills=wcfg["skills"] / 100,
    education=wcfg["education"] / 100,
    experience=wcfg["experience"] / 100,
    semantic_similarity=wcfg["similarity"] / 100,
)
top_n = wcfg["top_n"]
blind_mode = st.session_state.blind_mode

st.markdown(
    """
    <div class="hero-box">
      <div style="margin-bottom:0.35rem;">
        <span class="chip chip-amber">Weighted Evidence NLP</span>
        <span class="chip chip-slate">PDF · DOCX · TXT · Blind Mode</span>
      </div>
      <div class="hero-title">HireLens — AI Resume Screening System</div>
      <p class="hero-sub">Evidence-based resume analysis, skill gap detection, structured interview prompts, and human-in-the-loop recruiter decisions.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

screening = st.session_state.latest_screening

if page == "Dashboard":
    st.subheader("Recruitment Overview")
    fb_stats = feedback_analytics()
    runs = list_recent_runs(limit=20)

    if not screening:
        with st.container(border=True):
            st.markdown("#### Quick-Start Checklist")
            st.markdown(
                "1. **Paste a Job Description** (or load the bundled sample JD) in **Upload & Screening**.\n"
                "2. **Upload PDF, DOCX, or TXT resumes** (or include the 3 bundled sample resumes).\n"
                "3. **Inspect Evidence** per skill in **Candidate Details**, compare 2–4 candidates on the radar chart, and export CSV/PDF reports."
            )
            if runs or fb_stats["total"]:
                st.caption(f"History on disk: {len(runs)} saved run(s) · {fb_stats['total']} logged recruiter decision(s).")
            if st.button("Run Quick Preview with Bundled Sample Resumes", type="primary"):
                if _run_sample_preview(blind_mode, weights, wcfg):
                    st.rerun()
    else:
        details = screening["details"]
        for d in details:
            d["display_name"] = d["anon_name"] if blind_mode else d["file_name"]
        valid_scores = [d["score"] for d in details if d["score"] is not None]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Current Batch", len(details))
        m2.metric("Top Score", f"{max(valid_scores):.1f}%" if valid_scores else "N/A")
        m3.metric("Average Score", f"{sum(valid_scores) / len(valid_scores):.1f}%" if valid_scores else "N/A")
        m4.metric("Saved Runs", len(runs))
        cov_fig = _build_skill_coverage_chart(details, screening["job"].get("skills", []))
        if cov_fig is not None:
            st.markdown("#### Required Skill Coverage Across Candidates")
            st.plotly_chart(cov_fig, use_container_width=True)

    if fb_stats["total"] > 0:
        st.markdown("#### Recruiter Feedback Breakdown")
        f1, f2, f3 = st.columns(3)
        f1.metric("Good Match", fb_stats["Good match"])
        f2.metric("Needs Further Review", fb_stats["Needs further review"])
        f3.metric("Not a Match", fb_stats["Not a match"])
        st.caption("Feedback counts reflect manual recruiter decisions stored in SQLite (no automatic model retraining is performed).")

elif page == "Upload & Screening":
    in_col1, in_col2 = st.columns([3, 2], gap="large")
    with in_col1:
        hdr1, hdr2 = st.columns([3, 2])
        hdr1.subheader("1. Job Description")
        if hdr2.button("Load sample JD", use_container_width=True):
            st.session_state.jd_input = SAMPLE_JOB_DESCRIPTION
            st.rerun()
        job_text = st.text_area(
            "Paste job description",
            key="jd_input",
            height=210,
            placeholder="Paste role responsibilities, required skills, degree requirements, and years of experience...",
            label_visibility="collapsed",
        )
    with in_col2:
        st.subheader("2. Candidate Resumes")
        uploads = st.file_uploader(
            "Upload resumes (PDF, DOCX, or TXT)",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=True,
            help="Text-based PDFs, DOCX (including tables), and UTF-8 TXT files are supported. Scanned PDFs require OCR.",
        )
        use_samples = st.checkbox(
            "Include bundled sample resumes (3 candidates)",
            value=False,
        )

    active_files = list(uploads or [])
    if use_samples and SAMPLE_RESUMES_DIR.is_dir():
        existing_names = {f.name for f in active_files}
        for sample_path in sorted(SAMPLE_RESUMES_DIR.glob("*.txt")):
            if sample_path.name not in existing_names:
                active_files.append(_SampleUpload(sample_path))

    if st.button("Analyze & Rank Resumes", type="primary", disabled=not job_text.strip() or not active_files):
        try:
            with st.spinner("Extracting evidence and scoring candidates..."):
                batch, errors, duplicate_notes = _execute_screening_batch(
                    active_files, job_text, blind_mode, weights, wcfg
                )
        except (TypeError, ValueError) as error:
            st.error(str(error))
            st.stop()

        if errors:
            st.warning(f"Skipped {len(errors)} file(s) due to parsing errors.")
            for filename, message in errors:
                st.caption(f"• {filename}: {message}")
        if duplicate_notes:
            st.info("Duplicate file notice: " + " | ".join(duplicate_notes))

        if not batch:
            st.error("No resumes could be processed.")
        else:
            st.session_state.latest_screening = batch
            st.success(f"Screened {len(batch['rows'])} resume(s) cleanly (Saved as Run #{batch['run_id']}). Open **Candidate Results** or **Candidate Details** in the sidebar.")

elif page == "Candidate Results":
    if not screening:
        st.info("Run a screening batch in **Upload & Screening** first, or load the bundled sample candidates below.")
        if st.button("Load Bundled Sample Batch", type="primary"):
            if _run_sample_preview(blind_mode, weights, wcfg):
                st.rerun()
    else:
        details = screening["details"]
        for d in details:
            d["display_name"] = d["anon_name"] if blind_mode else d["file_name"]

        display_rows = []
        for r in screening["rows"]:
            row_copy = dict(r)
            row_copy["Candidate"] = r["Anonymous label"] if blind_mode else r["Candidate file"]
            display_rows.append(row_copy)

        df = pd.DataFrame(display_rows)
        df.sort_values("Evidence score (%)", ascending=False, na_position="last", inplace=True)
        df.reset_index(drop=True, inplace=True)
        df.index += 1

        st.subheader("Ranked Candidates")
        for rank, cand in enumerate(details[:top_n], start=1):
            sc_str = f"{cand['score']:.1f}%" if cand["score"] is not None else "N/A"
            pills = _skill_pills(cand["matched_skills"][:6], "chip-amber")
            st.markdown(
                f"""
                <div class="result-card">
                  <div style="display:flex; justify-content:space-between; align-items:center;">
                    <strong style="color:#F8FAFC; font-size:1.02rem;">#{rank} {html.escape(cand['display_name'])}</strong>
                    <span class="chip chip-amber">Score: {sc_str}</span>
                  </div>
                  <div style="color:#94A3B8; font-size:0.82rem; margin:0.25rem 0;">
                    Education: {html.escape(cand['edu_label'])} · Experience: {html.escape(cand['exp_label'])}
                  </div>
                  <div>{pills}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with st.expander("View full comparison table"):
            cols = ["Candidate", "Evidence score (%)", "Skills evidence (%)", "Education evidence", "Experience evidence", "Text similarity (%)", "Matched skills"]
            st.dataframe(df[cols].head(top_n), use_container_width=True)

        chart_df = df.dropna(subset=["Evidence score (%)"]).head(top_n)
        if not chart_df.empty:
            st.subheader("Score Overview")
            st.plotly_chart(_build_ranking_chart(chart_df), use_container_width=True)

        st.caption("Match scores summarize observable text evidence and are not a probability of hiring success. Human review is required.")

elif page == "Candidate Details":
    if not screening:
        st.info("Run a screening batch in **Upload & Screening** first.")
    else:
        details = screening["details"]
        for d in details:
            d["display_name"] = d["anon_name"] if blind_mode else d["file_name"]
        names = [d["display_name"] for d in details]
        selected = st.selectbox("Select candidate", names)
        cand = next(d for d in details if d["display_name"] == selected)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Heuristic Evidence Index", f"{cand['score']:.1f}%" if cand["score"] is not None else "N/A")
        m2.metric("Skills Match", f"{cand['skills_pct']:.1f}%" if cand["skills_pct"] is not None else "N/A")
        m3.metric("Experience", cand["exp_label"])
        m4.metric("Education", cand["edu_label"])

        st.markdown("#### Transparent Heuristic Score Formula")
        st.caption("This index is a weighted heuristic over detected text—not a calibrated probability of hiring success.")
        if cand.get("formula_breakdown"):
            st.dataframe(pd.DataFrame(cand["formula_breakdown"]), use_container_width=True, hide_index=True)
        for reason in cand["explanations"]:
            st.caption(f"• {reason}")

        st.markdown("#### Interactive Evidence-Based Requirement Matching")
        st.caption("Click any requirement below to inspect the exact resume sentences and match category.")
        ev_rows = cand["evidence_rows"]
        if ev_rows:
            btn_cols = st.columns(min(4, len(ev_rows)))
            inspected_key = f"inspected_req_{cand['anon_name']}"
            if inspected_key not in st.session_state:
                st.session_state[inspected_key] = ev_rows[0]["Requirement"]
            for idx, r in enumerate(ev_rows):
                badge_icon = "✅" if r["Status"] in {"Exact Match", "Semantic Match", "Matched"} else "🟡" if r["Status"] in {"Partial Match", "Uncertain Match", "Partial"} else "⬜"
                if btn_cols[idx % len(btn_cols)].button(
                    f"{badge_icon} {r['Requirement']}",
                    key=f"ev_btn_{cand['anon_name']}_{idx}",
                    use_container_width=True,
                ):
                    st.session_state[inspected_key] = r["Requirement"]

            active_req = next((r for r in ev_rows if r["Requirement"] == st.session_state[inspected_key]), ev_rows[0])
            with st.container(border=True):
                st.markdown(f"**Requirement:** `{active_req['Requirement']}` · **Status:** `{active_req['Status']}` · **Confidence:** {active_req['Confidence']}")
                st.write(f"**Why:** {active_req['Why']}")
                excerpts = active_req.get("Excerpts") or []
                if excerpts:
                    st.markdown("**Supporting Resume Excerpt(s):**")
                    for ex in excerpts:
                        line_txt = blind_screening.redact_inline_pii(ex["line"]) if blind_mode else ex["line"]
                        highlighted = _highlight_resume_text(line_txt, [ex["term"]])
                        st.markdown(
                            f"<div style='margin-bottom:0.35rem;'><span class='chip chip-slate'>{html.escape(ex['section'])}</span> "
                            f"<span class='chip chip-teal'>{html.escape(ex['method'])}</span> {highlighted}</div>",
                            unsafe_allow_html=True,
                        )
                elif active_req["Evidence"] != "—":
                    st.code(active_req["Evidence"], language="text")

        table_cols = ["Requirement", "Type", "Status", "Section", "Method", "Confidence", "Evidence", "Why"]
        ev_df = pd.DataFrame([{k: r.get(k, "—") for k in table_cols} for r in ev_rows])
        st.dataframe(ev_df, use_container_width=True, hide_index=True)

        gap_col, qual_col = st.columns(2, gap="large")
        with gap_col:
            st.markdown("#### Skill Gap Analysis")
            gaps = cand["skill_gaps"]
            st.markdown("**Matched in Context**")
            st.markdown(_skill_pills(gaps["found_in_context"], "chip-green"), unsafe_allow_html=True)
            st.markdown("**Keyword Only / Adjacent Skills**")
            st.markdown(_skill_pills(gaps["partial_or_keyword_only"], "chip-amber"), unsafe_allow_html=True)
            st.markdown("**Missing Skills**")
            st.markdown(_skill_pills(gaps["missing_skills"], "chip-red"), unsafe_allow_html=True)
            if gaps["interview_focus"]:
                st.markdown("**Interview Focus Areas**")
                for f in gaps["interview_focus"]:
                    st.caption(f"• {f}")

        with qual_col:
            st.markdown("#### Resume Quality Feedback (Separate from Suitability)")
            rq = cand["resume_quality"]
            st.metric("Clarity & Structure Score", f"{rq['quality_score']}/100")
            for s in rq["strengths"]:
                st.success(s)
            for iss in rq["issues"]:
                st.warning(iss)
            st.caption(rq["note"])

        with st.expander("View Resume Text"):
            text_to_show = blind_screening.redact_personal_info(cand["raw_text"]) if blind_mode else cand["raw_text"]
            st.markdown(
                f"<div class='resume-preview'>{_highlight_resume_text(text_to_show, cand['matched_skills'])}</div>",
                unsafe_allow_html=True,
            )

        st.divider()
        st.markdown("#### Record Recruiter Feedback")
        with st.form(f"feedback_{cand['anon_name']}"):
            decision = st.radio("Decision", ["Good match", "Needs further review", "Not a match"], horizontal=True)
            reason = st.text_input("Primary reason", placeholder="e.g., Strong Django/PostgreSQL project evidence")
            notes = st.text_area("Optional notes", height=80)
            if st.form_submit_button("Save Feedback"):
                if not reason.strip():
                    st.error("Please enter a primary reason.")
                else:
                    save_feedback(
                        candidate_label=cand["display_name"],
                        decision=decision,
                        reason=reason,
                        notes=notes,
                        run_id=screening["run_id"],
                    )
                    st.success("Feedback saved to SQLite history.")

elif page == "Compare Candidates":
    if not screening or len(screening["details"]) < 2:
        st.info("Screen at least 2 resumes in **Upload & Screening** to compare candidates.")
    else:
        details = screening["details"]
        for d in details:
            d["display_name"] = d["anon_name"] if blind_mode else d["file_name"]
        names = [d["display_name"] for d in details]
        chosen = st.multiselect("Select 2 to 4 candidates to compare", names, default=names[:min(2, len(names))], max_selections=4)
        if len(chosen) < 2:
            st.warning("Select at least 2 candidates.")
        else:
            selected_cands = [next(d for d in details if d["display_name"] == n) for n in chosen]
            st.plotly_chart(_build_multi_radar(selected_cands), use_container_width=True)
            cols = st.columns(len(selected_cands), gap="medium")
            for col, cand in zip(cols, selected_cands):
                with col.container(border=True):
                    st.markdown(f"**{cand['display_name']}**")
                    st.metric("Score", f"{cand['score']:.1f}%" if cand["score"] is not None else "N/A")
                    st.caption(f"Education: {cand['edu_label']}")
                    st.caption(f"Experience: {cand['exp_label']}")
                    st.markdown("**Strengths (Matched)**")
                    st.markdown(_skill_pills(cand["matched_skills"], "chip-green"), unsafe_allow_html=True)
                    st.markdown("**Gaps (Not Detected)**")
                    st.markdown(_skill_pills(cand["missing_skills"], "chip-red"), unsafe_allow_html=True)
                    if cand["projects"]:
                        st.markdown("**Projects**")
                        for p in cand["projects"][:2]:
                            st.caption(f"• {p[:90]}")

elif page == "Interview Questions":
    if not screening:
        st.info("Run a screening batch in **Upload & Screening** first.")
    else:
        details = screening["details"]
        for d in details:
            d["display_name"] = d["anon_name"] if blind_mode else d["file_name"]
        names = [d["display_name"] for d in details]
        selected = st.selectbox("Select candidate for tailored questions", names)
        cand = next(d for d in details if d["display_name"] == selected)
        st.subheader(f"Interview Guide — {cand['display_name']}")
        for category, qs in cand["interview_questions"].items():
            with st.container(border=True):
                st.markdown(f"**{category}**")
                for q in qs:
                    st.markdown(f"- {q}")

elif page == "Reports":
    if not screening:
        st.info("Run a screening batch in **Upload & Screening** to export reports.")
    else:
        st.subheader("Export Comparison Reports")
        rows = screening["rows"]
        c1, c2 = st.columns(2)
        c1.download_button(
            "Download CSV Report",
            csv_report(rows),
            "hirelens_comparison.csv",
            "text/csv",
            use_container_width=True,
        )
        c2.download_button(
            "Download PDF Report",
            pdf_report({**screening["job"], "scoring_weights": screening["weight_summary"]}, rows),
            "hirelens_comparison.pdf",
            "application/pdf",
            use_container_width=True,
        )

elif page == "Screening History":
    st.subheader("Saved Screening Runs (SQLite)")
    runs = list_recent_runs(limit=10)
    if not runs:
        st.info("No screening runs recorded yet.")
    else:
        for run in runs:
            with st.expander(f"Run #{run['id']} · {run['candidate_count']} candidates · {run['created_at']}"):
                st.write("**JD Skills:**", ", ".join(run["requirements"].get("skills", [])) or "None")
                st.dataframe(get_run_candidates(run["id"]), use_container_width=True, hide_index=True)

    st.subheader("Recruiter Feedback Log")
    fb_rows = list_feedback(limit=20)
    if fb_rows:
        st.dataframe(pd.DataFrame(fb_rows), use_container_width=True, hide_index=True)
    else:
        st.info("No recruiter feedback recorded yet.")

elif page == "Settings":
    st.subheader("Scoring Weights & Display Settings")
    st.caption("Adjust factor weights (0–100%). Missing factors in a resume are automatically renormalized.")
    wcfg = st.session_state.weights_cfg
    s_w = st.slider("Skills (%)", 0, 100, wcfg["skills"], 5)
    e_w = st.slider("Education (%)", 0, 100, wcfg["education"], 5)
    x_w = st.slider("Experience (%)", 0, 100, wcfg["experience"], 5)
    t_w = st.slider("Text similarity (%)", 0, 100, wcfg["similarity"], 5)
    n_show = st.slider("Candidates to display", 1, 20, wcfg["top_n"])

    if s_w + e_w + x_w + t_w == 0:
        st.warning("At least one weight must be above 0%.")
    else:
        st.session_state.weights_cfg = {
            "skills": s_w,
            "education": e_w,
            "experience": x_w,
            "similarity": t_w,
            "top_n": n_show,
        }
    if st.button("Reset to Default (50 / 20 / 15 / 15)"):
        st.session_state.weights_cfg = {"skills": 50, "education": 20, "experience": 15, "similarity": 15, "top_n": 10}
        st.rerun()
