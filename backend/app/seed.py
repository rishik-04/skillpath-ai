"""Idempotent database seeder and schema-sync helper for SkillPath AI."""

from __future__ import annotations

import json
from sqlalchemy.orm import Session

from app.models import (
    Assessment,
    Job,
    JobSkill,
    LearningResource,
    Question,
    Skill,
    User,
    UserSkill,
)
from app.security import hash_password
from app.services.ml_registry import (
    get_jobs_catalog,
    get_questions_catalog,
    get_resources_catalog,
    get_skills_catalog,
)
from ml.gap_engine import compute_final_proficiency

QUESTIONS_PER_ATTEMPT = {
    "Python": 20,
    "Statistics": 20,
    "SQL": 20,
    "Machine Learning": 20,
    "NumPy": 15,
    "Pandas": 15,
    "Pandas & NumPy": 15,
    "Data Visualization": 15,
}


def seed_database(db: Session) -> None:
    """Populate and incrementally sync reference skills, jobs, questions, resources, and demo user."""
    existing_skills = {s.skill_name: s for s in db.query(Skill).all()}
    for item in get_skills_catalog():
        if item["skill_name"] not in existing_skills:
            db.add(
                Skill(
                    skill_name=item["skill_name"],
                    category=item["category"],
                    aliases_json=json.dumps(item.get("aliases", [])),
                    prerequisites_json=json.dumps(item.get("prerequisites", [])),
                )
            )
    db.commit()

    skill_by_name = {s.skill_name: s for s in db.query(Skill).all()}

    if db.query(Job).count() == 0:
        for job_data in get_jobs_catalog():
            job = Job(
                title=job_data["title"],
                category=job_data["category"],
                description=job_data["description"],
                education_req=job_data.get("education_req", ""),
                experience_level=job_data.get("experience_level", ""),
                alternative_roles_json=json.dumps(job_data.get("alternative_roles", [])),
            )
            db.add(job)
            db.flush()

            for req in job_data["skills"]:
                sk = skill_by_name.get(req["skill_name"])
                if sk is None:
                    continue
                db.add(
                    JobSkill(
                        job_id=job.job_id,
                        skill_id=sk.skill_id,
                        importance=req["importance"],
                        required_level=req["required_level"],
                        is_required=req.get("is_required", True),
                    )
                )
        db.commit()

    # Sync questions per skill: if catalog has more questions than DB for a skill, insert missing ones
    questions_by_skill = {}
    for q in get_questions_catalog():
        questions_by_skill.setdefault(q["skill_name"], []).append(q)

    for skill_name, q_list in questions_by_skill.items():
        sk = skill_by_name.get(skill_name)
        if sk is None:
            continue
        per_attempt = QUESTIONS_PER_ATTEMPT.get(skill_name, min(10, len(q_list)))

        assessment = db.query(Assessment).filter(Assessment.skill_id == sk.skill_id).first()
        if assessment is None:
            assessment = Assessment(
                skill_id=sk.skill_id,
                difficulty="Mixed",
                title=f"{skill_name} Technical Proficiency Assessment",
                time_limit_minutes=max(10, per_attempt),
                questions_per_attempt=per_attempt,
            )
            db.add(assessment)
            db.flush()
        else:
            assessment.questions_per_attempt = per_attempt
            assessment.time_limit_minutes = max(10, per_attempt)

        existing_texts = {
            row.question_text
            for row in db.query(Question.question_text).filter(Question.skill_id == sk.skill_id).all()
        }
        for q in q_list:
            if q["question_text"] in existing_texts:
                continue
            db.add(
                Question(
                    assessment_id=assessment.assessment_id,
                    skill_id=sk.skill_id,
                    topic=q.get("topic", "Core Fundamentals"),
                    difficulty=q["difficulty"],
                    question_type=q.get("question_type", "mcq"),
                    question_text=q["question_text"],
                    code_snippet=q.get("code_snippet"),
                    options_json=json.dumps(q["options"]),
                    correct_answer=q["correct_answer"],
                    explanation=q.get("explanation", ""),
                )
            )
    db.commit()

    # Sync curated learning resources
    existing_res_pairs = {
        (r.skill_id, r.url) for r in db.query(LearningResource.skill_id, LearningResource.url).all()
    }
    for entry in get_resources_catalog():
        sk = skill_by_name.get(entry["skill_name"])
        if sk is None:
            continue
        for res in entry.get("resources", []):
            if (sk.skill_id, res["url"]) in existing_res_pairs:
                continue
            db.add(
                LearningResource(
                    skill_id=sk.skill_id,
                    title=res["title"],
                    provider=res.get("provider", ""),
                    resource_type=res.get("resource_type", "Course"),
                    difficulty=res.get("difficulty", "Beginner"),
                    url=res["url"],
                    estimated_hours=res.get("estimated_hours", 5),
                )
            )
    db.commit()

    # Create a ready-to-explore Demo Student account
    if db.query(User).filter(User.email == "demo@skillpath.ai").first() is None:
        ds_job = db.query(Job).filter(Job.title == "Data Scientist").first()
        demo_user = User(
            name="Aarav Sharma (Demo Student)",
            email="demo@skillpath.ai",
            password_hash=hash_password("demo1234"),
            education="B.Tech in Computer Science",
            branch="Data Science & AI",
            year="3rd Year",
            interests="Data Science, Applied Machine Learning, Analytics",
            experience_years=0.5,
            target_job_id=ds_job.job_id if ds_job else None,
            profile_version=1,
            is_verified=True,
        )
        db.add(demo_user)
        db.flush()

        demo_skills = [
            ("Python", 75.0, 55.0, True, "Built data cleaning scripts and course mini-projects"),
            ("SQL", 50.0, 75.0, True, "Completed PostgreSQL joins & reporting assignments"),
            ("Statistics", 50.0, None, False, "Coursework in probability and hypothesis testing"),
            ("Pandas & NumPy", 50.0, None, False, "Exploratory notebooks on Kaggle datasets"),
            ("Machine Learning", 25.0, 25.0, True, "Trained introductory linear regression model"),
            ("Excel", 75.0, None, False, "Pivot tables and college event budgeting"),
            ("Data Visualization", 50.0, None, False, "Matplotlib & Seaborn plots"),
        ]
        for s_name, s_self, s_test, verified, proj in demo_skills:
            sk = skill_by_name.get(s_name)
            if sk is None:
                continue
            final_score = compute_final_proficiency(s_self, s_test)
            db.add(
                UserSkill(
                    user_id=demo_user.user_id,
                    skill_id=sk.skill_id,
                    self_rating=s_self,
                    verified_score=s_test,
                    final_score=final_score,
                    is_verified=verified,
                    project_experience=proj,
                )
            )
        db.commit()
