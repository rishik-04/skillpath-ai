"""Loads curated datasets, builds ML engine singletons, and converts DB profiles for ML scoring."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Dict, List

from sqlalchemy.orm import Session, joinedload

from app.config import DATA_DIR
from app.models import Job, JobSkill, Skill, User, UserSkill
from ml.matching_engine import CareerMatchingEngine
from ml.nlp_extractor import JobDescriptionSkillExtractor


def _load_json(filename: str) -> list:
    path = DATA_DIR / filename
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def get_skills_catalog() -> List[dict]:
    return _load_json("skills.json")


@lru_cache(maxsize=1)
def get_jobs_catalog() -> List[dict]:
    return _load_json("jobs.json")


@lru_cache(maxsize=1)
def get_resources_catalog() -> List[dict]:
    return _load_json("learning_resources.json")


@lru_cache(maxsize=1)
def get_questions_catalog() -> List[dict]:
    base = _load_json("questions.json")
    bank_dir = DATA_DIR / "question_banks"
    expanded: List[dict] = []
    expanded_skills = set()

    if bank_dir.exists():
        for bank_file in sorted(bank_dir.glob("*_questions.json")):
            with open(bank_file, "r", encoding="utf-8") as f:
                items = json.load(f)
                for q in items:
                    expanded_skills.add(q["skill_name"])
                    expanded.append(q)

    # Keep specialized skills from base questions.json that aren't superseded by expanded banks
    merged = list(expanded)
    for q in base:
        if q["skill_name"] not in expanded_skills:
            q_copy = dict(q)
            q_copy.setdefault("topic", "Core Fundamentals")
            merged.append(q_copy)

    # Also populate "Pandas & NumPy" combined bank from NumPy (30) + Pandas (30)
    numpy_qs = [q for q in expanded if q["skill_name"] == "NumPy"][:30]
    pandas_qs = [q for q in expanded if q["skill_name"] == "Pandas"][:30]
    for q in numpy_qs + pandas_qs:
        q_copy = dict(q)
        q_copy["skill_name"] = "Pandas & NumPy"
        merged.append(q_copy)

    return merged


@lru_cache(maxsize=1)
def get_job_descriptions_corpus() -> List[dict]:
    return _load_json("job_descriptions.json")


@lru_cache(maxsize=1)
def get_evaluation_benchmark() -> List[dict]:
    return _load_json("evaluation_benchmark.json")


@lru_cache(maxsize=1)
def get_matching_engine() -> CareerMatchingEngine:
    return CareerMatchingEngine(
        skills_catalog=get_skills_catalog(),
        job_profiles=get_jobs_catalog(),
        use_sentence_transformer=False,
    )


@lru_cache(maxsize=1)
def get_jd_extractor() -> JobDescriptionSkillExtractor:
    train_texts = [
        jd["description"]
        for jd in get_job_descriptions_corpus()
        if jd.get("split") == "train"
    ]
    return JobDescriptionSkillExtractor(
        skills_catalog=get_skills_catalog(),
        corpus_texts=train_texts,
    )


def build_user_skill_map(db: Session, user_id: int) -> Dict[str, dict]:
    """Return {skill_name: {skill_id, self_rating, verified_score, final_score, is_verified, project_experience}}."""
    rows = (
        db.query(UserSkill)
        .options(joinedload(UserSkill.skill))
        .filter(UserSkill.user_id == user_id)
        .all()
    )
    result: Dict[str, dict] = {}
    for row in rows:
        result[row.skill.skill_name] = {
            "skill_id": row.skill_id,
            "self_rating": row.self_rating,
            "verified_score": row.verified_score,
            "final_score": row.final_score,
            "is_verified": row.is_verified,
            "project_experience": row.project_experience,
        }
    return result


def job_row_to_profile(job: Job) -> dict:
    return {
        "job_id": job.job_id,
        "title": job.title,
        "category": job.category,
        "description": job.description,
        "education_req": job.education_req,
        "experience_level": job.experience_level,
        "alternative_roles": json.loads(job.alternative_roles_json or "[]"),
        "skills": [
            {
                "skill_id": js.skill_id,
                "skill_name": js.skill.skill_name,
                "required_level": js.required_level,
                "importance": js.importance,
                "is_required": js.is_required,
            }
            for js in job.job_skills
        ],
    }


def get_skill_categories_map(db: Session) -> Dict[str, str]:
    return {s.skill_name: s.category for s in db.query(Skill).all()}
