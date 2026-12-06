"""Career matching, eligibility ranking, and skill gap analysis routes."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import CareerMatch, Job, JobSkill, User
from app.schemas import CareerEvaluateRequest
from app.security import get_current_user
from app.services.career_sync import evaluate_and_persist_career
from app.services.ml_registry import (
    build_user_skill_map,
    get_matching_engine,
    get_skill_categories_map,
    job_row_to_profile,
)
from ml.gap_engine import analyze_skill_gaps

router = APIRouter(prefix="/api", tags=["career"])


@router.get("/jobs")
def list_jobs(db: Session = Depends(get_db)):
    jobs = (
        db.query(Job)
        .options(joinedload(Job.job_skills).joinedload(JobSkill.skill))
        .order_by(Job.category, Job.title)
        .all()
    )
    return [job_row_to_profile(j) for j in jobs]


@router.get("/jobs/{job_id}")
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = (
        db.query(Job)
        .options(joinedload(Job.job_skills).joinedload(JobSkill.skill))
        .filter(Job.job_id == job_id)
        .first()
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Job role not found")
    return job_row_to_profile(job)


@router.post("/career/evaluate")
def evaluate_career(
    payload: CareerEvaluateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = evaluate_and_persist_career(
        db=db,
        user=current_user,
        target_job_id=payload.target_job_id,
        refresh_existing_roadmap=False,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Target job role not found")
    return result


@router.get("/career/eligible")
def get_eligible_careers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user_skill_map = build_user_skill_map(db, current_user.user_id)
    engine = get_matching_engine()
    ranked = engine.rank_hybrid(user_skill_map)
    job_id_by_title = {j.title: j.job_id for j in db.query(Job).all()}

    return {
        "profile_version": current_user.profile_version,
        "target_job_id": current_user.target_job_id,
        "matches": [
            {**asdict(m), "job_id": job_id_by_title.get(m.job_title)}
            for m in ranked
        ],
    }


@router.get("/career/history")
def get_career_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(CareerMatch)
        .options(joinedload(CareerMatch.job))
        .filter(CareerMatch.user_id == current_user.user_id)
        .order_by(CareerMatch.profile_version.asc(), CareerMatch.match_score.desc())
        .all()
    )
    grouped = {}
    for r in rows:
        ver = r.profile_version
        grouped.setdefault(ver, {"profile_version": ver, "evaluated_at": r.evaluated_at.isoformat() if r.evaluated_at else None, "scores": {}})
        grouped[ver]["scores"][r.job.title] = r.match_score
    return list(grouped.values())


@router.get("/skills/gaps")
def get_skill_gaps(
    job_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resolved_job_id = job_id or current_user.target_job_id
    if resolved_job_id is None:
        first_job = db.query(Job).order_by(Job.job_id).first()
        if first_job is None:
            raise HTTPException(status_code=404, detail="No jobs configured")
        resolved_job_id = first_job.job_id

    job = (
        db.query(Job)
        .options(joinedload(Job.job_skills).joinedload(JobSkill.skill))
        .filter(Job.job_id == resolved_job_id)
        .first()
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Job role not found")

    user_skill_map = build_user_skill_map(db, current_user.user_id)
    gaps = analyze_skill_gaps(user_skill_map, job_row_to_profile(job), get_skill_categories_map(db))
    return {
        "job_id": job.job_id,
        "job_title": job.title,
        "profile_version": current_user.profile_version,
        "gaps": [asdict(g) for g in gaps],
    }
