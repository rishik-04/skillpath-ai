"""Isolated resume upload & NLP skill-seeding routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Skill, User, UserSkill
from app.routers.profile import get_profile
from app.security import get_current_user
from app.services.ml_registry import get_jd_extractor
from ml.resume_parser import extract_text_from_resume, parse_resume_skills

router = APIRouter(prefix="/api/skills", tags=["resume"])


@router.post("/parse-resume")
async def parse_resume_endpoint(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Extract text from an uploaded PDF/DOCX resume, detect canonical skills &
    project/internship technologies via NLP, and return confirmation suggestions
    without mutating saved ratings or verified test scores.
    """
    content = await file.read()
    try:
        raw_text = extract_text_from_resume(file.filename or "resume.pdf", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    extractor = get_jd_extractor()
    skill_id_by_name = {s.skill_name: s.skill_id for s in db.query(Skill).all()}

    existing_rows = (
        db.query(UserSkill)
        .filter(UserSkill.user_id == current_user.user_id)
        .all()
    )
    existing_map = {
        row.skill_id: {
            "self_rating": row.self_rating,
            "verified_score": row.verified_score,
            "is_verified": row.is_verified,
            "project_experience": row.project_experience,
        }
        for row in existing_rows
    }

    parsed = parse_resume_skills(
        raw_text=raw_text,
        extractor=extractor,
        existing_user_skills=existing_map,
        skill_id_by_name=skill_id_by_name,
    )
    return {
        "filename": file.filename,
        "extracted_char_count": len(raw_text),
        **parsed,
    }


@router.delete("/resume-seed")
def reset_resume_seeded_skills(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Reset only unverified skills tagged with source == 'resume' back to Not learned (0)
    and clear their project notes, leaving manually entered and test-verified skills intact.
    """
    user_skills = (
        db.query(UserSkill)
        .filter(UserSkill.user_id == current_user.user_id)
        .all()
    )
    reset_count = 0
    for us in user_skills:
        if us.source == "resume" and us.verified_score is None and not us.is_verified:
            us.self_rating = 0.0
            us.project_experience = ""
            us.final_score = 0.0
            us.source = "manual"
            reset_count += 1

    if reset_count > 0:
        current_user.profile_version += 1
        db.commit()

    updated_profile = get_profile(current_user=current_user, db=db)
    return {
        **updated_profile,
        "reset_count": reset_count,
        "message": f"Reset {reset_count} resume-seeded skill{'s' if reset_count != 1 else ''} (verified & manual skills preserved).",
    }


@router.delete("/reset-unverified")
def reset_all_unverified_skills(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Reset all unverified self-ratings to 0 and clear their project experience notes
    while preserving any skill backed by a verified test score (0.70 Verified Test protection).
    """
    user_skills = (
        db.query(UserSkill)
        .filter(UserSkill.user_id == current_user.user_id)
        .all()
    )
    reset_count = 0
    for us in user_skills:
        if us.verified_score is None and not us.is_verified:
            had_data = float(us.self_rating) > 0 or bool(us.project_experience) or us.source != "manual"
            us.self_rating = 0.0
            us.project_experience = ""
            us.final_score = 0.0
            us.source = "manual"
            if had_data:
                reset_count += 1

    if reset_count > 0:
        current_user.profile_version += 1
        db.commit()

    updated_profile = get_profile(current_user=current_user, db=db)
    return {
        **updated_profile,
        "reset_count": reset_count,
        "message": f"Reset {reset_count} unverified skill{'s' if reset_count != 1 else ''} (verified test scores preserved).",
    }
