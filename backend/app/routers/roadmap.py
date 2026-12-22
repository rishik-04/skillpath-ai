"""Personalized learning roadmap generation and progress tracking routes."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import (
    Job,
    JobSkill,
    LearningResource,
    Question,
    Roadmap,
    RoadmapItem,
    Skill,
    User,
)
from app.schemas import (
    RoadmapGenerateRequest,
    RoadmapProgressRequest,
    RoadmapStageStatusRequest,
)
from app.security import get_current_user
from app.services.career_sync import create_or_refresh_roadmap
from app.services.ml_registry import (
    build_user_skill_map,
    get_matching_engine,
    get_skill_categories_map,
    job_row_to_profile,
)
from ml.gap_engine import analyze_skill_gaps
from ml.roadmap_engine import get_milestone_deliverables

router = APIRouter(prefix="/api/roadmap", tags=["roadmap"])


def _gap_level_label(current_score: float, gap_score: float) -> str:
    if current_score < 35 or gap_score >= 45:
        return "Beginner"
    if current_score < 65 or gap_score >= 20:
        return "Intermediate"
    return "Advanced"


def _serialize_roadmap(db: Session, roadmap: Roadmap) -> dict:
    skill_ids = [item.skill_id for item in roadmap.items]
    resources_by_skill = {}
    if skill_ids:
        for res in db.query(LearningResource).filter(LearningResource.skill_id.in_(skill_ids)).all():
            resources_by_skill.setdefault(res.skill_id, []).append(
                {
                    "resource_id": res.resource_id,
                    "title": res.title,
                    "provider": res.provider,
                    "resource_type": res.resource_type,
                    "difficulty": res.difficulty,
                    "url": res.url,
                    "estimated_hours": res.estimated_hours,
                }
            )

    assessment_skill_ids = {
        row.skill_id for row in db.query(Question.skill_id).distinct().all()
    }

    user_skills = build_user_skill_map(db, roadmap.user_id)
    target_req_map = {}
    if roadmap.target_job:
        for js in roadmap.target_job.job_skills:
            target_req_map[js.skill_id] = js.required_level

    starting_verified_skills = [
        {
            "skill_name": name,
            "final_score": round(info["final_score"], 1),
            "is_verified": info["is_verified"],
        }
        for name, info in user_skills.items()
        if info.get("is_verified") and info.get("final_score", 0) > 0
    ]
    starting_verified_skills.sort(key=lambda s: -s["final_score"])

    target_match_score = None
    if roadmap.target_job:
        engine = get_matching_engine()
        match = engine.evaluate_job_hybrid(user_skills, job_row_to_profile(roadmap.target_job))
        target_match_score = match.match_score

    items_payload = []
    for item in roadmap.items:
        sk = item.skill
        u_sk = user_skills.get(sk.skill_name, {})
        curr = round(float(u_sk.get("final_score", 0.0)), 1)
        req_level = round(float(target_req_map.get(item.skill_id, curr + item.gap_score)), 1)
        items_payload.append(
            {
                "item_id": item.item_id,
                "skill_id": item.skill_id,
                "skill_name": sk.skill_name,
                "category": sk.category,
                "prerequisites": json.loads(sk.prerequisites_json or "[]"),
                "stage_order": item.stage_order,
                "priority": item.priority,
                "gap_score": item.gap_score,
                "gap_level": _gap_level_label(curr, item.gap_score),
                "required_score": req_level,
                "status": item.status,
                "action_summary": item.action_summary,
                "milestone_project": item.milestone_project,
                "deliverables": get_milestone_deliverables(sk.skill_name, sk.category),
                "reassessment_required": item.reassessment_required,
                "current_score": curr,
                "is_verified": u_sk.get("is_verified", False),
                "has_assessment": item.skill_id in assessment_skill_ids,
                "resources": resources_by_skill.get(item.skill_id, []),
                "updated_at": item.updated_at.isoformat() if item.updated_at else None,
            }
        )

    completed_count = sum(1 for i in items_payload if i["status"] == "completed")
    return {
        "roadmap_id": roadmap.roadmap_id,
        "target_job_id": roadmap.target_job_id,
        "target_job_title": roadmap.target_job.title if roadmap.target_job else "",
        "target_match_score": target_match_score,
        "starting_verified_skills": starting_verified_skills,
        "profile_version": roadmap.profile_version,
        "created_at": roadmap.created_at.isoformat() if roadmap.created_at else None,
        "total_items": len(items_payload),
        "completed_items": completed_count,
        "items": items_payload,
    }


@router.post("/generate")
def generate_roadmap_endpoint(
    payload: RoadmapGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_job_id = payload.target_job_id or current_user.target_job_id
    if target_job_id is None:
        first_job = db.query(Job).order_by(Job.job_id).first()
        if first_job is None:
            raise HTTPException(status_code=404, detail="No jobs configured")
        target_job_id = first_job.job_id

    job = (
        db.query(Job)
        .options(joinedload(Job.job_skills).joinedload(JobSkill.skill))
        .filter(Job.job_id == target_job_id)
        .first()
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Target job role not found")

    if current_user.target_job_id != job.job_id:
        current_user.target_job_id = job.job_id

    user_skill_map = build_user_skill_map(db, current_user.user_id)
    gaps = analyze_skill_gaps(user_skill_map, job_row_to_profile(job), get_skill_categories_map(db))
    skill_by_name = {s.skill_name: s for s in db.query(Skill).all()}

    roadmap = create_or_refresh_roadmap(db, current_user, job, gaps, skill_by_name)
    db.commit()

    saved = (
        db.query(Roadmap)
        .options(
            joinedload(Roadmap.target_job).joinedload(Job.job_skills).joinedload(JobSkill.skill),
            joinedload(Roadmap.items).joinedload(RoadmapItem.skill),
        )
        .filter(Roadmap.roadmap_id == roadmap.roadmap_id)
        .first()
    )
    return _serialize_roadmap(db, saved)


@router.get("")
def get_latest_roadmap(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roadmap = (
        db.query(Roadmap)
        .options(
            joinedload(Roadmap.target_job).joinedload(Job.job_skills).joinedload(JobSkill.skill),
            joinedload(Roadmap.items).joinedload(RoadmapItem.skill),
        )
        .filter(Roadmap.user_id == current_user.user_id)
        .order_by(Roadmap.roadmap_id.desc())
        .first()
    )
    if roadmap is None:
        return {"roadmap_id": None, "items": [], "total_items": 0, "completed_items": 0}
    return _serialize_roadmap(db, roadmap)


def _apply_stage_status(db: Session, current_user: User, item_id: int, new_status: str) -> dict:
    item = (
        db.query(RoadmapItem)
        .join(Roadmap, RoadmapItem.roadmap_id == Roadmap.roadmap_id)
        .options(joinedload(RoadmapItem.skill))
        .filter(RoadmapItem.item_id == item_id, Roadmap.user_id == current_user.user_id)
        .first()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Roadmap item not found")

    item.status = new_status
    db.commit()
    db.refresh(item)

    notice = (
        f"Marked {item.skill.skill_name} learning module as completed. "
        f"Take or retake the {item.skill.skill_name} assessment to verify your new proficiency and update career matches."
        if new_status == "completed"
        else f"Updated {item.skill.skill_name} status to {new_status.replace('_', ' ')}."
    )

    return {
        "item_id": item.item_id,
        "skill_id": item.skill_id,
        "skill_name": item.skill.skill_name,
        "status": item.status,
        "reassessment_required": item.reassessment_required,
        "notice": notice,
    }


@router.patch("/progress")
def update_roadmap_progress(
    payload: RoadmapProgressRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update learning status (`not_started`, `in_progress`, `completed`)."""
    return _apply_stage_status(db, current_user, payload.item_id, payload.status)


@router.patch("/stages/{stage_id}/status")
def update_roadmap_stage_status(
    stage_id: int,
    payload: RoadmapStageStatusRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Stage-scoped status update endpoint (`not_started`, `in_progress`, `completed`)."""
    return _apply_stage_status(db, current_user, stage_id, payload.status)
