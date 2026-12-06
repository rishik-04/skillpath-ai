"""
Generate SkillPath_AI_Interview_and_Architecture_Guide.pdf in the project root.

Usage:
    pip install reportlab
    python generate_interview_guide.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from xml.sax.saxutils import escape

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.pdfgen import canvas
    from reportlab.platypus import (
        HRFlowable,
        KeepTogether,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )
except ImportError:
    print("ReportLab is not installed. Run: pip install reportlab", file=sys.stderr)
    sys.exit(1)


PROJECT_ROOT = Path(__file__).resolve().parent
OUTPUT_PDF = PROJECT_ROOT / "SkillPath_AI_Interview_and_Architecture_Guide.pdf"

# Color palette (clean slate + indigo technical aesthetic)
NAVY = colors.HexColor("#1e1b4b")
INDIGO = colors.HexColor("#4f46e5")
INDIGO_LIGHT = colors.HexColor("#eef2ff")
SLATE_900 = colors.HexColor("#0f172a")
SLATE_700 = colors.HexColor("#334155")
SLATE_500 = colors.HexColor("#64748b")
SLATE_200 = colors.HexColor("#e2e8f0")
SLATE_50 = colors.HexColor("#f8fafc")
EMERALD_BG = colors.HexColor("#ecfdf5")
EMERALD_BORDER = colors.HexColor("#10b981")
AMBER_BG = colors.HexColor("#fffbeb")
AMBER_BORDER = colors.HexColor("#f59e0b")


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas adding running header and 'Page X of Y' footer."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int):
        page_num = self._pageNumber
        width, height = letter
        if page_num > 1:
            self.saveState()
            self.setStrokeColor(SLATE_200)
            self.setLineWidth(0.6)
            self.line(0.75 * inch, height - 0.58 * inch, width - 0.75 * inch, height - 0.58 * inch)
            self.setFont("Helvetica-Bold", 8)
            self.setFillColor(INDIGO)
            self.drawString(0.75 * inch, height - 0.48 * inch, "SKILLPATH AI")
            self.setFont("Helvetica", 8)
            self.setFillColor(SLATE_500)
            self.drawRightString(width - 0.75 * inch, height - 0.48 * inch, "Interview & Technical Architecture Guide")
            self.restoreState()

        self.saveState()
        self.setStrokeColor(SLATE_200)
        self.setLineWidth(0.6)
        self.line(0.75 * inch, 0.58 * inch, width - 0.75 * inch, 0.58 * inch)
        self.setFont("Helvetica", 8)
        self.setFillColor(SLATE_500)
        self.drawString(0.75 * inch, 0.42 * inch, "SkillPath AI — Codebase Reference (React + FastAPI + Scikit-learn)")
        self.drawRightString(width - 0.75 * inch, 0.42 * inch, f"Page {page_num} of {total_pages}")
        self.restoreState()


def build_styles():
    base = getSampleStyleSheet()
    styles = {
        "CoverEyebrow": ParagraphStyle(
            "CoverEyebrow",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            textColor=INDIGO,
            spaceAfter=6,
        ),
        "CoverTitle": ParagraphStyle(
            "CoverTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=29,
            textColor=NAVY,
            alignment=TA_LEFT,
            spaceAfter=8,
        ),
        "CoverSubtitle": ParagraphStyle(
            "CoverSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=11.5,
            leading=16,
            textColor=SLATE_700,
            spaceAfter=14,
        ),
        "H1": ParagraphStyle(
            "H1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            textColor=NAVY,
            spaceBefore=14,
            spaceAfter=6,
            keepWithNext=True,
        ),
        "H2": ParagraphStyle(
            "H2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11.5,
            leading=15,
            textColor=INDIGO,
            spaceBefore=10,
            spaceAfter=4,
            keepWithNext=True,
        ),
        "Body": ParagraphStyle(
            "Body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            textColor=SLATE_700,
            spaceAfter=5,
        ),
        "Bullet": ParagraphStyle(
            "Bullet",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.3,
            leading=13,
            textColor=SLATE_700,
            leftIndent=14,
            firstLineIndent=-9,
            spaceAfter=3.5,
        ),
        "CalloutTitle": ParagraphStyle(
            "CalloutTitle",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=13,
            textColor=NAVY,
            spaceAfter=3,
        ),
        "Code": ParagraphStyle(
            "Code",
            parent=base["Code"],
            fontName="Courier",
            fontSize=8.3,
            leading=11.5,
            textColor=SLATE_900,
        ),
        "TableHead": ParagraphStyle(
            "TableHead",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.white,
        ),
        "TableCell": ParagraphStyle(
            "TableCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.3,
            leading=11.2,
            textColor=SLATE_700,
        ),
        "TableCode": ParagraphStyle(
            "TableCode",
            parent=base["Normal"],
            fontName="Courier",
            fontSize=7.8,
            leading=10.5,
            textColor=SLATE_900,
        ),
        "QTitle": ParagraphStyle(
            "QTitle",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.8,
            leading=13.2,
            textColor=NAVY,
            spaceAfter=3,
            keepWithNext=True,
        ),
    }
    return styles


def callout_box(title: str, body_lines: list[str], styles, bg=INDIGO_LIGHT, border=INDIGO, is_code=False):
    content = []
    if title:
        content.append(Paragraph(escape(title), styles["CalloutTitle"]))
    style_key = "Code" if is_code else "Body"
    for line in body_lines:
        if is_code:
            content.append(Paragraph(escape(line).replace(" ", "&nbsp;"), styles["Code"]))
        else:
            content.append(Paragraph(line, styles[style_key]))
    tbl = Table([[content]], colWidths=[7.0 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("LINEBEFORE", (0, 0), (0, -1), 3.5, border),
                ("BOX", (0, 0), (-1, -1), 0.5, SLATE_200),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    return KeepTogether([tbl, Spacer(1, 6)])


def styled_table(headers: list[str], rows: list[list[str]], col_widths: list[float], styles, code_cols=None):
    code_cols = code_cols or set()
    data = [[Paragraph(escape(h), styles["TableHead"]) for h in headers]]
    for row in rows:
        formatted_row = []
        for idx, cell in enumerate(row):
            st = styles["TableCode"] if idx in code_cols else styles["TableCell"]
            formatted_row.append(Paragraph(escape(cell), st))
        data.append(formatted_row)

    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE_50]),
                ("GRID", (0, 0), (-1, -1), 0.45, SLATE_200),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tbl


def bullet(text: str, styles):
    return Paragraph(f"• {text}", styles["Bullet"])


def section_header(num: str, title: str, styles):
    return KeepTogether(
        [
            Paragraph(f"{num}. {escape(title)}", styles["H1"]),
            HRFlowable(width="100%", thickness=1.2, color=INDIGO, spaceAfter=6),
        ]
    )


def build_pdf():
    styles = build_styles()
    doc = SimpleDocTemplate(
        str(OUTPUT_PDF),
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title="SkillPath AI — Interview & Architecture Guide",
        author="SkillPath AI Engineering",
    )

    story = []

    # -------------------------------------------------------------------------
    # COVER / HEADER BANNER
    # -------------------------------------------------------------------------
    story.append(Paragraph("TECHNICAL INTERVIEW & SYSTEM DESIGN GUIDE", styles["CoverEyebrow"]))
    story.append(Paragraph("SkillPath AI — Complete Architecture & ML Implementation Reference", styles["CoverTitle"]))
    story.append(
        Paragraph(
            "Intelligent Skill Gap Analysis, Dual-Verified Proficiency Scoring, Hybrid Career Matching, "
            "and Prerequisite-Ordered Learning Roadmap System. Every path, formula, schema, and endpoint "
            "in this guide is verified directly against the workspace source code.",
            styles["CoverSubtitle"],
        )
    )
    story.append(
        styled_table(
            ["Repository Root", "Core Stack", "ML / NLP Engine", "Scale & Tests"],
            [
                [
                    "skillpath-ai/",
                    "React 18.3 + Vite 5.4 + Tailwind 3.4 + FastAPI 0.115 + SQLAlchemy 2.0",
                    "Scikit-learn TF-IDF, LSI TruncatedSVD / SentenceTransformers, Hybrid Scoring, Topological DAG",
                    "45 Skills · 10 Roles · 620+ Questions · Pytest Unit & E2E Suite",
                ]
            ],
            [1.1 * inch, 2.0 * inch, 2.2 * inch, 1.7 * inch],
            styles,
            code_cols={0},
        )
    )
    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 1: EXECUTIVE SUMMARY & PROBLEM STATEMENT
    # =========================================================================
    story.append(section_header("1", "Executive Summary & Problem Statement", styles))

    story.append(
        callout_box(
            "30-Second Elevator Pitch (Technical Interviews)",
            [
                "\"<b>SkillPath AI</b> is a full-stack ML career readiness platform built with <b>React, FastAPI, SQLAlchemy, and Scikit-learn</b>. "
                "Instead of trusting self-reported resume skills or hallucinating LLM roadmaps, it combines student self-ratings (30%) with "
                "randomized, topic-stratified technical assessments (70%) into a verified proficiency score. A hybrid explainable recommender "
                "ranks fit across 10 tech roles, computes weighted skill gaps, and builds a prerequisite-ordered visual roadmap that dynamically "
                "recalculates as the student passes reassessments.\""
            ],
            styles,
        )
    )

    story.append(
        callout_box(
            "2-Minute Architectural Pitch",
            [
                "\"Most career tools fail on two fronts: students overestimate skills on self-assessments, and static roadmaps ignore prerequisites "
                "or never adapt as skills improve. In SkillPath AI, we separated <b>self_rating</b> and <b>verified_score</b> in a 13-table "
                "relational schema so test evidence never overwrites self-perception and unassessed skills stay flagged as <i>Unverified</i> rather "
                "than zeroed out. On the ML side, I built and benchmarked three career matching engines—<b>Model A</b> (TF-IDF + Cosine baseline), "
                "<b>Model B</b> (Dense Semantic Embeddings via SentenceTransformers or offline TruncatedSVD), and <b>Model C</b> (a Hybrid Explainable "
                "scorer weighting skill attainment, vector cosine, semantic alignment, and test confidence)—evaluated via <b>Precision@3, Recall@3, "
                "NDCG@3, and Top-1 Accuracy</b> on an expert-reviewed benchmark. On top of that, a topological DAG scheduler orders gaps by "
                "prerequisites and <i>Priority = Gap × Importance</i>, renders an exportable PNG/PDF SVG flowchart, and includes a live NLP "
                "job-description matcher with Precision/Recall/F1 evaluation.\""
            ],
            styles,
            bg=EMERALD_BG,
            border=EMERALD_BORDER,
        )
    )

    story.append(Paragraph("1.1 Core Problems Solved", styles["H2"]))
    story.append(bullet("<b>Self-Reporting Inflation:</b> Combines subjective self-ratings with objective MCQ/code tests using a transparent 0.30/0.70 formula while keeping unattempted skills flagged as unverified rather than 0.", styles))
    story.append(bullet("<b>Blind Target-Role Pursuit:</b> Simultaneously evaluates readiness across all 10 curated industry roles so a student targeting ML Engineer also discovers immediate eligibility for Data Analyst or Python Developer.", styles))
    story.append(bullet("<b>Unstructured Learning Plans:</b> Replaces generic course lists with a prerequisite-enforced DAG roadmap (e.g., Python and Statistics before Machine Learning; ML before Deep Learning) backed by curated non-LLM URLs.", styles))
    story.append(bullet("<b>Static Recommendations:</b> Tracks <i>profile_version</i> snapshots across self-edits and reassessments so career scores, skill gaps, and roadmaps evolve dynamically after every test.", styles))

    story.append(Paragraph("1.2 End-to-End 7-Step User Workflow", styles["H2"]))
    story.append(
        styled_table(
            ["Step", "Frontend View", "Core Action & Backend Sync"],
            [
                ["0. Auth & Verify", "AuthView.jsx", "Register (6-digit OTP via POST /api/auth/register + /verify-email), Sign In (403 prompt if unverified), Forgot/Reset Password (15-min OTP), or 1-click Demo Student bypass. First-time verified users route directly to Profile."],
                ["0b. Profile", "ProfileView.jsx", "Save education, branch, year, interests, experience_years, and target_job_id (PUT /api/profile increments profile_version). Demographic fields are strictly excluded from ML scoring."],
                ["1. My Skills", "SkillsView.jsx", "Self-rate 45 skills on standardized 0/25/50/75/100 scale + project notes (POST /api/profile/skills). Preserves existing verified_score. Primary CTA routes to Step 2 with skip confirmation if skills are unverified."],
                ["2. Skill Tests", "AssessmentView.jsx", "Dynamic non-repeating, topic-stratified quizzes from 620+ question bank across 6 question formats (POST /api/assessment/start & /submit). Computes S_final, retake analytics, and auto-recalculates career matches & roadmap."],
                ["3–4. Career & Gaps", "CareerDashboardView.jsx", "Select target job among 10 roles, inspect explainable hybrid match score, non-skill education/experience caveats, all-10-role eligibility chart, Gap/Priority table, and profile_version evolution curve."],
                ["5–6. Roadmap", "RoadmapView.jsx & VisualRoadmapFlowchart.jsx", "Full-width prerequisite-ordered SVG flowchart + unwrapped stage cards, PNG/PDF export, optimistic In Progress status on resource click, Completed stage retention on regenerate, and reassessment links."],
                ["7. Job Fit & Readiness", "MLLabView.jsx", "Plain-English readiness vs. Entry-Level (60%) & Strong Candidate (75%) hiring bars, clickable role preview cards, real JD matcher (+ Add to My Skills), and optional Developer / Model Accuracy toggle."],
            ],
            [1.05 * inch, 1.55 * inch, 4.4 * inch],
            styles,
            code_cols={1},
        )
    )
    story.append(Spacer(1, 8))

    # =========================================================================
    # SECTION 2: COMPLETE TECH STACK & JUSTIFICATION
    # =========================================================================
    story.append(section_header("2", "Complete Tech Stack & Engineering Justification", styles))
    story.append(
        styled_table(
            ["Layer", "Library / Version", "Where Used", "Why Chosen Over Alternatives"],
            [
                ["Frontend UI", "React ^18.3.1 + Vite ^5.4.11", "frontend/package.json, App.jsx", "Component-driven state sync across 7 views; Vite HMR & native ES proxy beats CRA webpack overhead."],
                ["Styling & Icons", "Tailwind CSS ^3.4.15 + lucide-react ^0.460.0", "frontend/tailwind.config.js, src/components/*", "Rapid utility-first responsive layout without CSS specificity collisions; lightweight tree-shakable icons."],
                ["Data Viz & Export", "Recharts ^2.13.3 + Custom SVG/Canvas/PDF 1.4", "CareerDashboardView, AssessmentView, VisualRoadmapFlowchart, roadmapExport.js", "Declarative React SVG charts; custom SVG->2x Canvas exporter generates crisp PNG and offline PDF 1.4 with zero external PDF deps."],
                ["Backend API", "FastAPI >=0.115.0 + Uvicorn >=0.30.0 + Pydantic >=2.9.0", "backend/app/main.py, routers/*, schemas.py", "Automatic OpenAPI/Swagger docs, strict Pydantic v2 validation, and cleaner dependency injection than Flask; lighter than Django for an ML API."],
                ["ORM & Database", "SQLAlchemy >=2.0.35 + SQLite (default) / PostgreSQL 16 (psycopg2-binary >=2.9.9)", "models.py, database.py, docker-compose.yml", "Zero-setup local SQLite default via DATABASE_URL while keeping full PostgreSQL compatibility in production via ORM."],
                ["Auth & Security", "Python stdlib hashlib.pbkdf2_hmac + hmac + secrets + smtplib", "security.py, routers/auth.py, services/mailer.py", "120k-iteration salted PBKDF2-SHA256 & HS256 JWT tokens avoid fragile Windows C-compiler bcrypt/passlib build errors."],
                ["ML & NLP", "scikit-learn >=1.5.0, numpy >=1.26.0, pandas >=2.2.0 (+ optional spaCy/SentenceTransformers)", "backend/ml/*.py", "Deterministic, explainable vector/TF-IDF/LSI models with zero LLM hallucination risk or API cost; graceful offline fallbacks."],
                ["Testing", "pytest >=8.3.0 + httpx >=0.27.0 (FastAPI TestClient)", "backend/tests/test_ml_pipeline.py, test_api_workflow.py", "Fast unit + full-stack ASGI integration testing without needing a running external server."],
            ],
            [0.95 * inch, 1.55 * inch, 1.45 * inch, 3.05 * inch],
            styles,
            code_cols={2},
        )
    )
    story.append(Spacer(1, 8))

    # =========================================================================
    # SECTION 3: SYSTEM ARCHITECTURE & DATA FLOW
    # =========================================================================
    story.append(section_header("3", "System Architecture & Data Flow", styles))
    story.append(
        Paragraph(
            "SkillPath AI uses a clean three-tier modular monolithic architecture: a <b>React 18 + Vite</b> single-page client, "
            "a <b>FastAPI</b> REST backend, and a relational <b>SQLite / PostgreSQL</b> database paired with an in-process "
            "<b>Scikit-learn ML/NLP engine</b> loaded as cached singletons via <font face='Courier'>@lru_cache</font> in "
            "<font face='Courier'>app/services/ml_registry.py</font>.",
            styles["Body"],
        )
    )
    story.append(
        callout_box(
            "Request Routing & Windows IPv4/IPv6 Proxy Architecture",
            [
                "Browser (http://localhost:5173)",
                "   |-- fetch('/api/*') + Authorization: Bearer <HS256 JWT>  [frontend/src/api.js]",
                "   v",
                "Vite Dev Proxy (frontend/vite.config.js -> target: http://127.0.0.1:8000)",
                "   |   (Explicit 127.0.0.1 avoids Windows Node IPv6 ::1 ECONNREFUSED)",
                "   v",
                "FastAPI Modular Routers (backend/app/main.py)",
                "   |-- /api/auth/*       -> security.py (PBKDF2 + HS256 JWT) + mailer.py (SMTP / Dev OTP)",
                "   |-- /api/profile/*    -> SQLAlchemy User & UserSkill (preserves self_rating & verified_score)",
                "   |-- /api/assessment/* -> Stratified Non-Repeating Selector + career_sync auto-recalculation",
                "   |-- /api/career/*     -> CareerMatchingEngine (Hybrid) + analyze_skill_gaps",
                "   |-- /api/roadmap/*    -> Topological DAG Sequencer + LearningResource persistence",
                "   +-- /api/ml/*         -> JobDescriptionSkillExtractor + Offline Model A/B/C Evaluation",
                "   v",
                "SQLAlchemy 2.0 ORM  -->  SQLite (backend/skillpath.db)  OR  PostgreSQL 16 (DATABASE_URL)",
            ],
            styles,
            is_code=True,
        )
    )

    story.append(Paragraph("3.1 Step-by-Step Lifecycle of the 4 Core Workflows", styles["H2"]))
    story.append(bullet("<b>(a) Dual Skill Verification Scoring:</b> <i>POST /api/assessment/start</i> fetches prior <i>AssessmentResult</i> IDs for (user_id, skill_id), filters by difficulty, and runs <i>_select_dynamic_questions()</i> round-robin across topics avoiding recent repeats. <i>POST /api/assessment/submit</i> grades answers, computes <i>test_score</i>, appends an immutable <i>AssessmentResult</i> row with topic analytics, updates <i>UserSkill.verified_score</i> without touching <i>self_rating</i>, computes <i>final_score = 0.30*self + 0.70*test</i>, increments <i>User.profile_version</i>, and invokes <i>evaluate_and_persist_career(..., refresh_existing_roadmap=True)</i>.", styles))
    story.append(bullet("<b>(b) Career Readiness & Role Matching:</b> <i>POST /api/career/evaluate</i> loads the user's <i>UserSkill</i> map via <i>build_user_skill_map()</i>, runs <i>CareerMatchingEngine.rank_hybrid()</i> across all 10 roles, persists versioned <i>CareerMatch</i> and <i>SkillGap</i> rows keyed by <i>profile_version</i>, and returns target evaluation, 9 alternative roles, and priority-sorted skill gaps.", styles))
    story.append(bullet("<b>(c) Prerequisite-Ordered Roadmap DAG Generation:</b> <i>POST /api/roadmap/generate</i> calls <i>create_or_refresh_roadmap()</i>. It reads any prior <i>Roadmap</i> for (user_id, target_job_id) to extract <i>prev_status_by_skill</i> and <i>prev_order_by_name</i>, runs topological sorting in <i>generate_learning_roadmap()</i> over all role skills (retaining mastered skills as <i>completed</i>), and stores <i>Roadmap</i> + <i>RoadmapItem</i> rows linked to curated <i>LearningResource</i> rows.", styles))
    story.append(bullet("<b>(d) Live JD Skill Extraction:</b> <i>POST /api/ml/extract-jd</i> passes raw job posting text to <i>JobDescriptionSkillExtractor.extract_summary()</i>, which splits clauses, detects required/preferred cues, matches longest-first regex boundaries over canonical names and aliases, computes TF-IDF weights against the training JD split, and returns grouped required/preferred lists for frontend coverage comparison.", styles))
    story.append(Spacer(1, 6))

    # =========================================================================
    # SECTION 4: DATABASE SCHEMA & DATA MODELING
    # =========================================================================
    story.append(section_header("4", "Database Schema & Data Modeling (13 SQLAlchemy Tables)", styles))
    story.append(
        Paragraph(
            "Defined in <font face='Courier'>backend/app/models.py</font>. Startup <font face='Courier'>lifespan()</font> runs "
            "<font face='Courier'>Base.metadata.create_all()</font>, executes <font face='Courier'>_ensure_schema_columns()</font> "
            "to safely migrate new columns via <font face='Courier'>ALTER TABLE</font>, seeds reference data idempotently, and "
            "backfills sequential per-skill attempt numbers.",
            styles["Body"],
        )
    )
    story.append(
        styled_table(
            ["Table (ORM Class)", "Primary Key", "Key Columns & Types", "Foreign Keys / Constraints & Purpose"],
            [
                ["users (User)", "user_id (PK)", "name, email (unique), password_hash, education, branch, year, interests, experience_years, profile_version, is_verified, verification_code, reset_token, reset_token_expires", "FK target_job_id -> jobs.job_id. Stores student profile, auth OTPs, and monotonic profile_version."],
                ["skills (Skill)", "skill_id (PK)", "skill_name (unique), category, aliases_json, prerequisites_json", "45 curated skills with NLP aliases and prerequisite DAG edges."],
                ["user_skills (UserSkill)", "id (PK)", "self_rating (Float), verified_score (Float nullable), final_score (Float), is_verified (Bool), project_experience, updated_at", "FK user_id -> users, skill_id -> skills; Unique(user_id, skill_id). Never overwrites self_rating with verified_score."],
                ["jobs (Job)", "job_id (PK)", "title (unique), category, description, education_req, experience_level, alternative_roles_json", "10 curated industry target roles with non-skill eligibility context."],
                ["job_skills (JobSkill)", "id (PK)", "importance (Float), required_level (Float), is_required (Bool)", "FK job_id -> jobs, skill_id -> skills; Unique(job_id, skill_id). Role skill weights."],
                ["assessments (Assessment)", "assessment_id (PK)", "difficulty, title, time_limit_minutes, questions_per_attempt", "FK skill_id -> skills. Configures 20 Qs/attempt (Python/SQL/Stats/ML) or 15 (NumPy/Pandas/Viz)."],
                ["questions (Question)", "question_id (PK)", "topic, difficulty, question_type, question_text, code_snippet, options_json, correct_answer, explanation", "FK assessment_id -> assessments, skill_id -> skills. 620+ questions across 6 formats."],
                ["assessment_results (AssessmentResult)", "result_id (PK)", "attempt_number, difficulty, score, total_questions, correct_count, question_ids_json, topic_breakdown_json, details_json, taken_at", "FK user_id -> users, assessment_id -> assessments, skill_id -> skills. Immutable per-attempt history."],
                ["career_matches (CareerMatch)", "id (PK)", "profile_version, match_score, compatibility_tier, explanation_json, evaluated_at", "FK user_id -> users, job_id -> jobs. Versioned compatibility snapshots for evolution chart."],
                ["skill_gaps (SkillGap)", "id (PK)", "profile_version, current_score, required_score, gap_score, priority_score, is_verified, evaluated_at", "FK user_id -> users, job_id -> jobs, skill_id -> skills. Versioned gap snapshots."],
                ["roadmaps (Roadmap)", "roadmap_id (PK)", "profile_version, created_at", "FK user_id -> users, target_job_id -> jobs. Links ordered RoadmapItem stages."],
                ["roadmap_items (RoadmapItem)", "item_id (PK)", "stage_order, priority, gap_score, status, action_summary, milestone_project, reassessment_required, updated_at", "FK roadmap_id -> roadmaps, skill_id -> skills. State machine: not_started -> in_progress -> completed."],
                ["learning_resources (LearningResource)", "resource_id (PK)", "title, provider, resource_type, difficulty, url, estimated_hours", "FK skill_id -> skills. Curated real external courses/docs (zero LLM-invented links)."],
            ],
            [1.15 * inch, 0.85 * inch, 2.55 * inch, 2.45 * inch],
            styles,
            code_cols={0, 1},
        )
    )
    story.append(Spacer(1, 6))
    story.append(
        callout_box(
            "Roadmap Stage State Transitions (RoadmapView.jsx & routers/roadmap.py)",
            [
                "• <b>not_started → in_progress</b>: Triggered manually OR optimistically via <i>handleResourceClick()</i> when clicking any curated learning resource link (persisted via <i>PATCH /api/roadmap/stages/{stage_id}/status</i> without blocking tab navigation).",
                "• <b>in_progress → completed</b>: Marked manually by the student (triggers reassessment reminder—does NOT inflate verified proficiency) OR assigned automatically on roadmap generation/refresh when <i>gap_score == 0 and is_verified == True</i>.",
                "• <b>Guardrail</b>: Resource clicks only transition when <i>status === 'not_started'</i>, preventing accidental downgrade of <i>completed</i> stages.",
            ],
            styles,
            bg=AMBER_BG,
            border=AMBER_BORDER,
        )
    )

    # =========================================================================
    # SECTION 5: CORE ALGORITHMS, FORMULAS & ML/NLP ENGINE
    # =========================================================================
    story.append(section_header("5", "Core Algorithms, Formulas & ML/NLP Engine (Deep Dive)", styles))

    story.append(Paragraph("5.1 Proficiency, Skill Gap & Priority Formulas (ml/gap_engine.py)", styles["H2"]))
    story.append(
        callout_box(
            "Exact Mathematical Formulas in Production Code",
            [
                "1. Combined Proficiency (when test verified):   S_final = 0.30 * S_self + 0.70 * S_test",
                "   (Unverified skills keep S_final = S_self with is_verified = False; never treated as 0.)",
                "2. Skill Gap:                                 Gap_i = max(0, Required_i - Current_i)",
                "3. Learning Priority Score:                   Priority_i = Gap_i * Importance_i",
                "4. Role Weight per Skill:                     w_i = Importance_i * (1.25 if is_required else 0.75)",
                "5. Confidence-Adjusted Attainment:            ratio_i = min(1.0, Current_i / Required_i) * (1.0 if verified else 0.85)",
                "6. Hybrid Compatibility Score (0..100):       H = (0.55*Attainment + 0.25*VecCosine + 0.10*SemanticSim + 0.10*VerifiedConf) * 100",
                "   (If required_coverage < 0.40, H is softly scaled by (0.75 + 0.625 * required_coverage).)",
            ],
            styles,
            is_code=True,
        )
    )

    story.append(Paragraph("5.2 Three-Model Comparison & Evaluation Methodology (ml/matching_engine.py & ml/evaluation.py)", styles["H2"]))
    story.append(
        styled_table(
            ["Model", "Representation & Scoring Logic", "Strengths & Limitations"],
            [
                ["Model A: TF-IDF + Cosine (Baseline)", "TfidfVectorizer(ngram_range=(1,2), stop_words='english') fit on job texts + taxonomy aliases; user skills repeated proportional to score/25; cosine_similarity.", "Fast lexical baseline, but treats all words purely as keywords and ignores proficiency thresholds, required vs. preferred priority, and verification confidence."],
                ["Model B: Semantic Embeddings", "SentenceTransformer('all-MiniLM-L6-v2') if enabled/installed, or deterministic offline char_wb (3..5) TF-IDF + TruncatedSVD(n_components<=24) L2-normalized embeddings.", "Captures surface/contextual similarity (e.g., PyTorch <-> Deep Learning) even without exact keyword overlap, but lacks explicit gap/requirement accounting."],
                ["Model C: Hybrid Explainable (Selected)", "Combines Weighted Proficiency Attainment (55%), Confidence-Weighted Canonical Skill-Vector Cosine (25%), Semantic Alignment (10%), and Verification Confidence (10%) with low-coverage penalty.", "Selected because it penalizes missing mandatory skills, rewards verified test evidence over unverified claims, and outputs per-skill matched/weak breakdowns."],
            ],
            [1.4 * inch, 2.8 * inch, 2.8 * inch],
            styles,
        )
    )
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<b>Offline Evaluation Metrics:</b> Evaluated in <font face='Courier'>run_model_comparison_experiment(k=3)</font> over 8 expert-reviewed "
            "held-out benchmark profiles (<font face='Courier'>evaluation_benchmark.json</font>): <b>Precision@3</b> (relevant roles in top 3 / 3), "
            "<b>Recall@3</b> (relevant roles in top 3 / total relevant), graded <b>NDCG@3</b> (discounting by <font face='Courier'>log2(rank+1)</font> "
            "with ordered relevance weights <font face='Courier'>2^rel - 1</font>), and <b>Top-1 Accuracy</b>. NLP extraction is evaluated separately on the "
            "held-out <font face='Courier'>test</font> split of <font face='Courier'>job_descriptions.json</font> (5 train / 5 test, avoiding leakage) via "
            "micro <b>Precision, Recall, and F1-score</b>.",
            styles["Body"],
        )
    )

    story.append(Paragraph("5.3 NLP Job Description Skill Extractor (ml/nlp_extractor.py)", styles["H2"]))
    story.append(bullet("<b>Taxonomy Alias Normalization:</b> Indexes every canonical skill, its aliases, and split compound tokens (splitting on '&amp;' and '/' for terms &gt;= 3 chars). Patterns are compiled with non-alphanumeric boundaries <font face='Courier'>(?&lt;![a-z0-9])term(?![a-z0-9])</font> and sorted longest-first so 'machine learning' matches before 'ml'.", styles))
    story.append(bullet("<b>Required vs. Preferred Clause Classification:</b> Splits postings on <font face='Courier'>[.\\n;]+</font> and tracks contextual mode via <i>REQUIRED_CUES</i> ('required', 'must have', 'essential', 'proficient in', 'mandatory') vs. <i>PREFERRED_CUES</i> ('preferred', 'nice to have', 'bonus', 'plus', 'optional').", styles))
    story.append(bullet("<b>TF-IDF Relevance &amp; Tokenization:</b> Scores extracted skills using a <font face='Courier'>TfidfVectorizer(ngram_range=(1,3))</font> fit solely on the training JD corpus, with optional <font face='Courier'>spaCy (en_core_web_sm)</font> lemmatization or regex fallback.", styles))

    story.append(Paragraph("5.4 Prerequisite-Aware Roadmap & Dynamic Question Sampling", styles["H2"]))
    story.append(bullet("<b>Topological DAG Scheduler (ml/roadmap_engine.py):</b> Iteratively selects skills whose prerequisites are already scheduled, breaking ties by <i>existing_stage_order</i> (when regenerating) or highest <i>Priority_i = Gap_i * Importance_i</i>, keeping mastered skills in place with <i>initial_status='completed'</i>.", styles))
    story.append(bullet("<b>Stratified Non-Repeating Quiz Selector (routers/assessment.py):</b> Separates candidate questions into <i>fresh_pool</i> (unseen in prior attempts) and <i>seen_pool</i> (ordered least-recently-seen first), interleaves Beginner/Intermediate/Advanced buckets inside each topic, and deals questions round-robin across all topics using <i>random.SystemRandom()</i>.", styles))
    story.append(Spacer(1, 6))

    # =========================================================================
    # SECTION 6: REST API REFERENCE
    # =========================================================================
    story.append(section_header("6", "Complete REST API Reference (23 Endpoints)", styles))
    story.append(
        styled_table(
            ["Method", "Endpoint", "Request Payload / Query", "Response Structure & Behavior"],
            [
                ["GET", "/api/health", "None", "{status: 'ok', service: 'SkillPath AI'}"],
                ["POST", "/api/auth/register", "{name, email, password, education, branch, year, interests, experience_years}", "201: Creates unverified User + 6-digit OTP; returns {requires_verification, dev_mode, dev_code}."],
                ["POST", "/api/auth/send-verification", "{email}", "Generates fresh 6-digit OTP; sends via SMTP or returns dev_code."],
                ["POST", "/api/auth/verify-email", "{email, code}", "Sets is_verified=True, clears code, returns {access_token, token_type, user}."],
                ["POST", "/api/auth/login", "{email, password}", "403 if !is_verified; else returns {access_token, token_type, user}."],
                ["POST", "/api/auth/forgot-password", "{email}", "Generates 15-min 6-digit reset_token; returns {message, expires_in_minutes, dev_mode, dev_code}."],
                ["POST", "/api/auth/reset-password", "{email, code, new_password}", "Validates OTP + UTC expiry, hashes new password, clears token, verifies user."],
                ["POST", "/api/auth/demo", "None", "1-click demo@skillpath.ai login bypassing OTP verification; returns JWT."],
                ["GET", "/api/skills", "None", "List of 45 taxonomy skills with aliases, prerequisites, has_assessment, question_count, questions_per_attempt."],
                ["GET / PUT", "/api/profile", "PUT: {name, education, branch, year, interests, experience_years, target_job_id}", "Returns student profile + skills array; PUT increments profile_version."],
                ["POST", "/api/profile/skills", "{skills: [{skill_id, self_rating, project_experience}]}", "Upserts self_rating, preserves verified_score, recomputes final_score, bumps profile_version."],
                ["POST", "/api/assessment/start", "{skill_id, difficulty}", "Returns stratified non-repeating questions (without answers), bank_size, attempt_number, fresh_question_count."],
                ["POST", "/api/assessment/submit", "{assessment_id, skill_id, difficulty, answers: [{question_id, selected_answer}]}", "Grades quiz, saves AssessmentResult, updates S_final, bumps profile_version, auto-syncs career & roadmap, returns retake/topic analytics."],
                ["GET", "/api/assessment/history", "?skill_id= (optional)", "Chronologically sequenced Attempt #1..N reversed to newest-first with deltas & topic breakdown."],
                ["GET", "/api/assessment/analytics", "?skill_id= (required)", "Cumulative attempts progression, strongest/weakest topics, and topic accuracy breakdown."],
                ["GET", "/api/jobs & /api/jobs/{id}", "Path param: job_id", "Returns 10 curated job roles (or 1 role) with required/preferred skills, education, experience, and alternatives."],
                ["POST", "/api/career/evaluate", "{target_job_id?}", "Runs Hybrid model across all 10 roles, persists CareerMatch & SkillGap snapshots, returns target eval, 9 alternatives, and gaps."],
                ["GET", "/api/career/eligible", "Bearer JWT", "Live hybrid ranking across all 10 roles for the current profile_version."],
                ["GET", "/api/career/history", "Bearer JWT", "Compatibility score progression grouped by profile_version for trend chart."],
                ["GET", "/api/skills/gaps", "?job_id= (optional)", "Ranked SkillGapItems sorted by Priority_i = Gap_i * Importance_i."],
                ["POST / GET", "/api/roadmap/generate & /api/roadmap", "POST: {target_job_id?}", "Generates/fetches prerequisite-ordered roadmap preserving stage_order & completed/in_progress statuses; includes has_assessment & verified anchors."],
                ["PATCH", "/api/roadmap/progress & /api/roadmap/stages/{id}/status", "{item_id?, status}", "Updates stage status (not_started|in_progress|completed) without altering verified proficiency."],
                ["POST / GET", "/api/ml/extract-jd, /job-descriptions, /evaluation", "POST: {description}", "Live NLP extractor summary, sample JD corpus, and offline Model A/B/C + NLP F1 evaluation report."],
            ],
            [0.85 * inch, 1.55 * inch, 1.85 * inch, 2.75 * inch],
            styles,
            code_cols={1, 2},
        )
    )
    story.append(Spacer(1, 8))

    # =========================================================================
    # SECTION 7: KEY ENGINEERING CHALLENGES & SOLUTIONS
    # =========================================================================
    story.append(section_header("7", "Key Engineering Challenges, Edge Cases & How They Were Solved", styles))
    challenges = [
        ("1. Preserving Verified Scores When Self-Ratings Change", "In UserSkill (models.py) and POST /api/profile/skills (profile.py), self_rating and verified_score are stored in separate columns. Updating self-ratings never clears verified_score, and unassessed skills return S_self flagged is_verified=False rather than 0."),
        ("2. Target Role Desynchronization Across Views", "Switching target roles in Steps 3–4 previously left RoadmapView displaying a stale cached roadmap. CareerDashboardView now updates shared profile state optimistically while guarding Step 5 navigation during evaluation, and RoadmapView runs syncOrGenerateRoadmap whenever profile.target_job_id or profile_version changes."),
        ("3. Retaining Completed Stages on Roadmap Regeneration", "Originally roadmap_engine.py filtered out gap_score == 0 skills, deleting mastered stages after passing a test. Now all role skills are retained, existing_stage_order preserves original stage numbers, and gap==0 & is_verified skills automatically receive status='completed'."),
        ("4. Optimistic In Progress Transition on Resource Clicks", "Clicking external learning links left stages stuck on Not Started. RoadmapView.handleResourceClick() immediately flips not_started -> in_progress in local state (updating both stage cards and SVG flowchart nodes) and persists via PATCH /api/roadmap/stages/{id}/status while guarding against downgrading completed stages."),
        ("5. Duplicate Attempt #1 Labels & Preselection Fallbacks", "Pre-migration rows got DEFAULT 1 on attempt_number, and clicking unbanked Roadmap skills fell back visually to skills[0] (Data Visualization). Fixed via startup _backfill_attempt_numbers(), dynamic chronological sequencing in GET /api/assessment/history, string-normalized matching by skill_id/name, and has_assessment guards on Roadmap stage cards."),
        ("6. SVG Flowchart Text Truncation, Viewport Scroll & Center-Spine Routing", "Replaced fixed heights and slice('...') truncation in VisualRoadmapFlowchart.jsx with wrapTextLines() + dynamic rowHeight + calcPillWidth() for badges, added a 120px center spine gutter (x=520..640) so arrows never pass behind cards, and added useLayoutEffect scroll reset on view toggle."),
        ("7. Windows IPv4/IPv6 Proxy Refusals & SQLite Teardown Locks", "Node.js resolved localhost to IPv6 ::1 while Uvicorn bound IPv4 127.0.0.1:8000, causing ECONNREFUSED 500s. Fixed vite.config.js to target http://127.0.0.1:8000, added friendly unreachable error messages in api.js, and added engine.dispose() in test_api_workflow.py finally blocks to release SQLite file handles before unlink()."),
        ("8. Smooth Auth Onboarding & Post-Verification Routing", "Implemented 6-digit OTP verification + 15-minute password reset with SMTP/dev-mode fallback, bypassed verification for the 1-click Demo Student, cleared stale localStorage tab keys on auth success, and routed newly verified users straight to Profile."),
    ]
    for title, desc in challenges:
        story.append(KeepTogether([Paragraph(f"<b>{escape(title)}:</b> {escape(desc)}", styles["Body"]), Spacer(1, 2)]))

    story.append(PageBreak())

    # =========================================================================
    # SECTION 8: TOP 15 TECHNICAL INTERVIEW QUESTIONS & MODEL ANSWERS
    # =========================================================================
    story.append(section_header("8", "Top 15 Technical Interview Questions & Model Answers", styles))

    qa_pairs = [
        ("Q1. Why did you choose a 0.30 Self + 0.70 Verified Test formula instead of pure test scores or ML regression?",
         "Pure test scores ignore practical project exposure when a student has a bad quiz day, while pure self-ratings suffer from Dunning-Kruger inflation. A transparent 0.30/0.70 linear blend anchors proficiency in objective evidence while preserving self-context, and keeps the formula explainable to students via our UI popover without needing massive labeled outcome data to fit weights."),
        ("Q2. How do you handle skills where the student has not taken a test yet?",
         "In gap_engine.py, compute_final_proficiency(self_rating, None) returns self_rating with is_verified=False rather than 0. However, in matching_engine.py, unverified skills receive an 0.85 attainment discount and contribute 0 to verification_confidence (10% of the hybrid score), encouraging verification without unfairly penalizing unassessed skills."),
        ("Q3. Why did you build three career matching models and how did you avoid data leakage in evaluation?",
         "Comparing Model A (TF-IDF baseline), Model B (Semantic LSI/SentenceTransformer), and Model C (Hybrid Explainable) demonstrates quantitatively why pure lexical or embedding similarity misses required-skill weighting and proficiency thresholds. For NLP extraction evaluation, job_descriptions.json is split into distinct train and test sets so TfidfVectorizer fits only on train postings before computing Precision/Recall/F1 on unseen test postings."),
        ("Q4. Why use a deterministic LSI TruncatedSVD fallback alongside SentenceTransformers?",
         "SentenceTransformers ('all-MiniLM-L6-v2') provides strong contextual embeddings, but requires downloading ~90 MB Hugging Face weights and PyTorch. Character n-gram TF-IDF (char_wb 3..5) projected via TruncatedSVD runs deterministically offline in milliseconds with scikit-learn alone, ensuring tests and local setups never fail due to network or GPU constraints."),
        ("Q5. Why avoid using an LLM to generate career roadmaps or extract job skills?",
         "LLMs can hallucinate non-existent course URLs or invent employer requirements. SkillPath AI treats curated occupational/skill JSON catalogs as the source of truth, extracts JD skills via bounded taxonomy matching, and links only verified resources from learning_resources.json—delivering zero-hallucination, deterministic, zero-cost recommendations."),
        ("Q6. How does your topological roadmap generator prevent dependency cycles and preserve user progress?",
         "generate_learning_roadmap() builds a prerequisite map and iteratively pops ready nodes whose prerequisites are no longer in the remaining set. If metadata ever contained an unexpected cycle (ready is empty), a safety fallback selects from remaining nodes so it never infinite-loops. On regeneration, create_or_refresh_roadmap() passes existing_stage_order and merges prior statuses while keeping gap==0 & verified skills as 'completed'."),
        ("Q7. How does dynamic question selection guarantee fresh retakes without hurting topic coverage?",
         "_select_dynamic_questions() loads question IDs from prior AssessmentResult rows for that user and skill, partitions candidates into unseen fresh_pool and least-recently-seen seen_pool, shuffles difficulty buckets inside each topic, and deals questions round-robin across all topics. Thus Attempt 2 for Python draws 20 completely disjoint questions spanning all 10 topics."),
        ("Q8. Why did you implement password hashing and JWTs with Python stdlib instead of passlib/bcrypt and PyJWT?",
         "On Windows and Python 3.12+, passlib + bcrypt frequently break due to native wheel/version mismatches. Using stdlib hashlib.pbkdf2_hmac('sha256', ..., 120_000) with per-user 16-byte random salts, hmac.compare_digest, and HMAC-SHA256 signed base64url JWTs achieves strong cryptographic security with zero external native dependencies."),
        ("Q9. How do you ensure fairness and prevent demographic bias in career recommendations?",
         "Demographic and academic metadata (name, education, branch, year, interests) are stored on User for display and non-skill employer context only. CareerMatchingEngine receives solely build_user_skill_map() (canonical technical skill scores and verification flags), making recommendations invariant to personal attributes."),
        ("Q10. How did you handle database schema evolution without a full Alembic migration pipeline?",
         "In app/main.py, startup lifespan runs Base.metadata.create_all() followed by _ensure_schema_columns(), which inspects existing table columns via SQLAlchemy inspect(engine) and issues safe ALTER TABLE ADD COLUMN statements for newly added columns like user verification fields, question topics, and assessment attempt_number—plus _backfill_attempt_numbers() for legacy rows."),
        ("Q11. How does your React frontend prevent stale target-role state and redundant API calls?",
         "App.jsx holds the canonical profile state. CareerDashboardView updates target_job_id optimistically before awaiting POST /api/career/evaluate and guards Step 5 navigation while evaluating. RoadmapView listens to [resolvedProfileJobId, profile.profile_version] and auto-regenerates whenever the stored roadmap's target_job_id or profile_version lags behind."),
        ("Q12. How does client-side PNG/PDF roadmap export work without backend rendering or external PDF libraries?",
         "VisualRoadmapFlowchart renders a pure vector SVG with computed multi-line bounding boxes. roadmapExport.js serializes the SVG via XMLSerializer onto a 2x scaled HTML5 Canvas for PNG export, and for PDF export encodes the high-res canvas as JPEG bytes wrapped inside a hand-built PDF 1.4 binary stream (/DCTDecode XObject), working completely offline."),
        ("Q13. What would break first if you scaled from SQLite to 100,000 concurrent users, and how would you migrate?",
         "SQLite's single-writer file lock and in-process synchronous evaluation would bottleneck first. Because we already use SQLAlchemy 2.0 and support PostgreSQL via DATABASE_URL (as in docker-compose.yml), migrating to managed PostgreSQL + connection pooling (PgBouncer), switching Alembic for migrations, caching ML singletons/evaluation results in Redis, and moving heavy embedding inference to async workers solves write contention and latency."),
        ("Q14. How would you scale the NLP Job Description Extractor beyond keyword/alias matching?",
         "Currently regex boundary + alias matching gives high precision with zero false inventions. At scale with thousands of noisy postings, we can combine fast dictionary matching with spaCy NER / fine-tuned token classification or SentenceTransformer cosine similarity against canonical skill descriptions above a calibrated threshold, using active learning on human-reviewed mismatches."),
        ("Q15. How do you handle cold-start users who have zero skills or zero assessments?",
         "New verified users land on Profile to set academic context and a target role, then Step 1 lets them enter self-ratings (which are never zeroed out even before taking quizzes). Even with 0 verified skills, the roadmap generator produces a complete prerequisite-ordered curriculum from Stage 1 up to the target role, while the UI offers a 1-click Demo Student account for instant exploration."),
    ]

    for q, a in qa_pairs:
        story.append(
            KeepTogether(
                [
                    Paragraph(escape(q), styles["QTitle"]),
                    Paragraph(escape(a), styles["Body"]),
                    Spacer(1, 3),
                ]
            )
        )

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Successfully generated: {OUTPUT_PDF}")


if __name__ == "__main__":
    build_pdf()
