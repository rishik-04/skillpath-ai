"""Unit tests for the SkillPath AI ML pipeline components."""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.ml_registry import (
    get_evaluation_benchmark,
    get_jd_extractor,
    get_job_descriptions_corpus,
    get_jobs_catalog,
    get_matching_engine,
    get_questions_catalog,
    get_resources_catalog,
    get_skills_catalog,
)
from ml.evaluation import run_model_comparison_experiment
from ml.gap_engine import analyze_skill_gaps, compute_final_proficiency
from ml.resume_parser import extract_text_from_resume, parse_resume_skills
from ml.roadmap_engine import generate_learning_roadmap, get_milestone_deliverables


def test_combined_proficiency_formula():
    assert compute_final_proficiency(75, 55) == 61.0
    # Unverified skills must NOT be treated as 0
    assert compute_final_proficiency(50, None) == 50.0


def test_skill_gap_calculation_and_unverified_flag():
    jobs = {j["title"]: j for j in get_jobs_catalog()}
    categories = {s["skill_name"]: s["category"] for s in get_skills_catalog()}
    user_map = {
        "Python": {"self_rating": 75, "verified_score": 75, "final_score": 75, "is_verified": True},
        "Statistics": {"self_rating": 50, "verified_score": None, "final_score": 50, "is_verified": False},
        "Machine Learning": {"self_rating": 25, "verified_score": 25, "final_score": 25, "is_verified": True},
    }
    gaps = analyze_skill_gaps(user_map, jobs["Data Scientist"], categories)
    gap_by_name = {g.skill_name: g for g in gaps}

    assert gap_by_name["Python"].gap_score == 5.0
    assert gap_by_name["Machine Learning"].gap_score == 60.0
    assert gap_by_name["Machine Learning"].priority_score == 60.0
    assert gap_by_name["Statistics"].is_verified is False
    assert gap_by_name["Statistics"].status == "unverified_claim"


def test_nlp_extractor_normalizes_and_splits_required_preferred():
    extractor = get_jd_extractor()
    jd = (
        "Required: strong Python programming, SQL queries, and scikit-learn. "
        "Nice to have: PyTorch deep learning and Docker containers."
    )
    summary = extractor.extract_summary(jd)
    req_names = {s["skill_name"] for s in summary["required_skills"]}
    pref_names = {s["skill_name"] for s in summary["preferred_skills"]}

    assert {"Python", "SQL", "Machine Learning"}.issubset(req_names)
    assert {"Deep Learning", "Docker"}.issubset(pref_names)


def test_roadmap_respects_prerequisites():
    jobs = {j["title"]: j for j in get_jobs_catalog()}
    categories = {s["skill_name"]: s["category"] for s in get_skills_catalog()}
    gaps = analyze_skill_gaps({}, jobs["Data Scientist"], categories)
    roadmap = generate_learning_roadmap(
        target_job_title="Data Scientist",
        gaps=gaps,
        skills_catalog=get_skills_catalog(),
        resources_catalog=get_resources_catalog(),
    )
    order = {step["skill_name"]: step["stage_order"] for step in roadmap}

    assert order["Python"] < order["Machine Learning"]
    assert order["Statistics"] < order["Machine Learning"]
    assert order["Machine Learning"] < order["Deep Learning"]


def test_roadmap_retains_mastered_skills_as_completed():
    jobs = {j["title"]: j for j in get_jobs_catalog()}
    categories = {s["skill_name"]: s["category"] for s in get_skills_catalog()}
    # Student already mastered SQL (gap == 0 and verified) for Data Scientist (required 75)
    user_map = {
        "SQL": {"self_rating": 80, "verified_score": 85, "final_score": 83.5, "is_verified": True},
    }
    gaps = analyze_skill_gaps(user_map, jobs["Data Scientist"], categories)
    roadmap = generate_learning_roadmap(
        target_job_title="Data Scientist",
        gaps=gaps,
        skills_catalog=get_skills_catalog(),
        resources_catalog=get_resources_catalog(),
    )
    by_name = {step["skill_name"]: step for step in roadmap}
    assert "SQL" in by_name
    assert by_name["SQL"]["gap_score"] == 0.0
    assert by_name["SQL"]["initial_status"] == "completed"


def test_matching_engine_and_evaluation_suite():
    engine = get_matching_engine()
    da_profile = {
        "SQL": {"self_rating": 80, "verified_score": 85, "final_score": 83.5, "is_verified": True},
        "Excel": {"self_rating": 75, "verified_score": 80, "final_score": 78.5, "is_verified": True},
        "Power BI": {"self_rating": 75, "verified_score": 75, "final_score": 75.0, "is_verified": True},
        "Statistics": {"self_rating": 75, "verified_score": 70, "final_score": 71.5, "is_verified": True},
        "Data Cleaning & EDA": {"self_rating": 75, "verified_score": 75, "final_score": 75.0, "is_verified": True},
    }
    ranked = engine.rank_hybrid(da_profile)
    assert ranked[0].job_title in ("Data Analyst", "BI Analyst")

    report = run_model_comparison_experiment(
        skills_catalog=get_skills_catalog(),
        job_profiles=get_jobs_catalog(),
        benchmark_profiles=get_evaluation_benchmark(),
        job_descriptions=get_job_descriptions_corpus(),
        k=3,
    )
    assert len(report["career_matching_comparison"]) == 3
    assert report["nlp_skill_extraction"]["micro_f1"] > 0.7


def test_expanded_question_bank_counts_and_diversity():
    questions = get_questions_catalog()
    counts = {}
    types_seen = set()
    for q in questions:
        counts[q["skill_name"]] = counts.get(q["skill_name"], 0) + 1
        types_seen.add(q.get("question_type"))
        assert q["correct_answer"] in q["options"]
        assert q.get("topic")

    assert counts["Python"] == 100
    assert counts["Statistics"] == 100
    assert counts["SQL"] == 100
    assert counts["Machine Learning"] == 100
    assert counts["NumPy"] == 60
    assert counts["Pandas"] == 60
    assert counts["Data Visualization"] == 60
    assert {"mcq", "output_prediction", "find_error", "code", "scenario", "conceptual"}.issubset(types_seen)


def _build_minimal_docx(paragraphs: list[str]) -> bytes:
    body_xml = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body_xml}</w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


def test_resume_parser_identifies_projects_and_protects_verified_skills():
    docx_bytes = _build_minimal_docx(
        [
            "Technical Skills",
            "Python, SQL, Docker",
            "Projects",
            "Built an ML API using FastAPI, Python, and Docker containers.",
            "Internships",
            "Data Engineering Intern working with SQL and ETL pipelines.",
        ]
    )
    raw = extract_text_from_resume("sample_resume.docx", docx_bytes)
    assert "FastAPI" in raw

    extractor = get_jd_extractor()
    skills_by_name = {s["skill_name"]: s["skill_id"] if "skill_id" in s else idx + 1 for idx, s in enumerate(get_skills_catalog())}
    existing = {
        skills_by_name["Python"]: {
            "self_rating": 75.0,
            "verified_score": 85.0,
            "is_verified": True,
            "project_experience": "Verified quiz skill",
        }
    }
    parsed = parse_resume_skills(
        raw_text=raw,
        extractor=extractor,
        existing_user_skills=existing,
        skill_id_by_name=skills_by_name,
    )
    by_name = {s["skill_name"]: s for s in parsed["suggestions"]}

    assert by_name["Python"]["preserve_verified"] is True
    assert by_name["Docker"]["suggested_rating"] == 75.0
    assert "projects" in by_name["Docker"]["sections"]
    assert by_name["SQL"]["suggested_rating"] == 75.0
    assert parsed["project_internship_count"] >= 2


def test_milestone_deliverables_checklist_present():
    deliverables = get_milestone_deliverables("Python", "Programming")
    assert len(deliverables) == 3
    assert all(isinstance(d, str) and len(d) > 10 for d in deliverables)

    fallback = get_milestone_deliverables("Custom Skill", "Cloud & DevOps")
    assert len(fallback) == 3


def test_zero_skills_returns_zero_compatibility():
    engine = get_matching_engine()
    empty_ranked = engine.rank_hybrid({})
    assert all(r.match_score == 0.0 for r in empty_ranked)

    zero_rated = engine.rank_hybrid(
        {"Python": {"self_rating": 0.0, "verified_score": None, "final_score": 0.0, "is_verified": False}}
    )
    assert all(r.match_score == 0.0 for r in zero_rated)
