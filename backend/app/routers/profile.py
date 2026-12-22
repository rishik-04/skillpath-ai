"""Student profile & skill self-assessment routes."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Assessment, Question, Skill, User, UserSkill
from app.schemas import ProfileUpdateRequest, UpdateSkillsRequest
from app.security import get_current_user
from ml.gap_engine import compute_final_proficiency

router = APIRouter(prefix="/api", tags=["profile"])


@router.get("/skills")
def list_skills(db: Session = Depends(get_db)):
    """Return all skills in the curated taxonomy along with assessment availability."""
    skills = db.query(Skill).order_by(Skill.category, Skill.skill_name).all()
    question_counts = {}
    for q in db.query(Question.skill_id).all():
        question_counts[q.skill_id] = question_counts.get(q.skill_id, 0) + 1
    per_attempt_map = {
        a.skill_id: a.questions_per_attempt
        for a in db.query(Assessment).all()
    }

    return [
        {
            "skill_id": s.skill_id,
            "skill_name": s.skill_name,
            "category": s.category,
            "aliases": json.loads(s.aliases_json or "[]"),
            "prerequisites": json.loads(s.prerequisites_json or "[]"),
            "has_assessment": question_counts.get(s.skill_id, 0) > 0,
            "question_count": question_counts.get(s.skill_id, 0),
            "questions_per_attempt": per_attempt_map.get(s.skill_id, 0),
        }
        for s in skills
    ]


@router.get("/profile")
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user_skills = (
        db.query(UserSkill)
        .options(joinedload(UserSkill.skill))
        .filter(UserSkill.user_id == current_user.user_id)
        .all()
    )

    question_counts = {}
    for q in db.query(Question.skill_id).all():
        question_counts[q.skill_id] = question_counts.get(q.skill_id, 0) + 1

    skills_payload = [
        {
            "skill_id": us.skill_id,
            "skill_name": us.skill.skill_name,
            "category": us.skill.category,
            "self_rating": us.self_rating,
            "verified_score": us.verified_score,
            "final_score": us.final_score,
            "is_verified": us.is_verified,
            "project_experience": us.project_experience,
            "source": getattr(us, "source", "manual") or "manual",
            "has_assessment": question_counts.get(us.skill_id, 0) > 0,
            "updated_at": us.updated_at.isoformat() if us.updated_at else None,
        }
        for us in user_skills
    ]
    skills_payload.sort(key=lambda item: (-item["final_score"], item["skill_name"]))

    return {
        "user_id": current_user.user_id,
        "name": current_user.name,
        "email": current_user.email,
        "education": current_user.education,
        "branch": current_user.branch,
        "year": current_user.year,
        "interests": current_user.interests,
        "experience_years": current_user.experience_years,
        "target_job_id": current_user.target_job_id,
        "profile_version": current_user.profile_version,
        "skills": skills_payload,
    }


@router.put("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    for field in ("name", "education", "branch", "year", "interests", "experience_years", "target_job_id"):
        val = getattr(payload, field)
        if val is not None:
            setattr(current_user, field, val)
    current_user.profile_version += 1
    db.commit()
    db.refresh(current_user)
    return get_profile(current_user=current_user, db=db)


@router.post("/profile/skills")
def update_profile_skills(
    payload: UpdateSkillsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Save student's self-reported skill levels (0, 25, 50, 75, 100 scale).
    Preserves any existing test-verified score (`verified_score`) and recalculates
    `final_score = 0.30 * S_self + 0.70 * S_test` when verified.
    """
    valid_skill_ids = {s.skill_id for s in db.query(Skill.skill_id).all()}

    for item in payload.skills:
        if item.skill_id not in valid_skill_ids:
            raise HTTPException(status_code=404, detail=f"Skill ID {item.skill_id} not found")

        existing = (
            db.query(UserSkill)
            .filter(UserSkill.user_id == current_user.user_id, UserSkill.skill_id == item.skill_id)
            .first()
        )
        if existing:
            changed = (
                float(existing.self_rating) != float(item.self_rating)
                or (existing.project_experience or "") != (item.project_experience or "")
            )
            existing.self_rating = float(item.self_rating)
            existing.project_experience = item.project_experience
            existing.final_score = compute_final_proficiency(existing.self_rating, existing.verified_score)
            if item.source is not None:
                if existing.verified_score is None and not existing.is_verified:
                    existing.source = item.source
            elif changed and existing.verified_score is None and not existing.is_verified:
                existing.source = "manual"
        else:
            db.add(
                UserSkill(
                    user_id=current_user.user_id,
                    skill_id=item.skill_id,
                    self_rating=float(item.self_rating),
                    verified_score=None,
                    final_score=compute_final_proficiency(item.self_rating, None),
                    is_verified=False,
                    project_experience=item.project_experience,
                    source=item.source or "manual",
                )
            )

    current_user.profile_version += 1
    db.commit()
    return get_profile(current_user=current_user, db=db)
