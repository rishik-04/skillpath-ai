"""Shared career evaluation, skill gap persistence, and roadmap synchronization helpers."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.models import (
    CareerMatch,
    Job,
    JobSkill,
    Roadmap,
    RoadmapItem,
    Skill,
    SkillGap,
    User,
)
from app.services.ml_registry import (
    build_user_skill_map,
    get_matching_engine,
    get_resources_catalog,
    get_skill_categories_map,
    get_skills_catalog,
    job_row_to_profile,
)
from ml.gap_engine import analyze_skill_gaps
from ml.roadmap_engine import generate_learning_roadmap


def create_or_refresh_roadmap(
    db: Session,
    user: User,
    target_job: Job,
    gaps: list,
    skill_by_name: dict,
) -> Roadmap:
    """
    Generate and persist a roadmap for (user, target_job), preserving prior
    stage_order and statuses while keeping mastered (gap == 0, verified) skills
    visible as 'completed'.
    """
    latest_rm = (
        db.query(Roadmap)
        .options(joinedload(Roadmap.items).joinedload(RoadmapItem.skill))
        .filter(Roadmap.user_id == user.user_id, Roadmap.target_job_id == target_job.job_id)
        .order_by(Roadmap.roadmap_id.desc())
        .first()
    )
    prev_status_by_skill = {}
    prev_order_by_name = None
    if latest_rm is not None and latest_rm.items:
        prev_status_by_skill = {item.skill_id: item.status for item in latest_rm.items}
        prev_order_by_name = {
            item.skill.skill_name: item.stage_order
            for item in latest_rm.items
            if item.skill is not None
        }

    plan = generate_learning_roadmap(
        target_job_title=target_job.title,
        gaps=gaps,
        skills_catalog=get_skills_catalog(),
        resources_catalog=get_resources_catalog(),
        existing_stage_order=prev_order_by_name,
    )
    new_rm = Roadmap(
        user_id=user.user_id,
        target_job_id=target_job.job_id,
        profile_version=user.profile_version,
    )
    db.add(new_rm)
    db.flush()

    for step in plan:
        sk = skill_by_name.get(step["skill_name"])
        if sk is None:
            continue
        if step.get("initial_status") == "completed":
            resolved_status = "completed"
        else:
            resolved_status = prev_status_by_skill.get(sk.skill_id, "not_started")

        db.add(
            RoadmapItem(
                roadmap_id=new_rm.roadmap_id,
                skill_id=sk.skill_id,
                stage_order=step["stage_order"],
                priority=step["priority_score"],
                gap_score=step["gap_score"],
                status=resolved_status,
                action_summary=step["action_summary"],
                milestone_project=step["milestone_project"],
                reassessment_required=True,
            )
        )
    return new_rm


def evaluate_and_persist_career(
    db: Session,
    user: User,
    target_job_id: Optional[int] = None,
    refresh_existing_roadmap: bool = False,
) -> Optional[dict]:
    """
    Recompute Hybrid career matches and skill gaps for `user` at their current
    `profile_version`, persist snapshots, and optionally refresh an active roadmap.
    """
    resolved_job_id = target_job_id or user.target_job_id
    if resolved_job_id is None:
        first_job = db.query(Job).order_by(Job.job_id).first()
        if first_job is None:
            return None
        resolved_job_id = first_job.job_id

    target_job = (
        db.query(Job)
        .options(joinedload(Job.job_skills).joinedload(JobSkill.skill))
        .filter(Job.job_id == resolved_job_id)
        .first()
    )
    if target_job is None:
        return None

    if user.target_job_id != target_job.job_id:
        user.target_job_id = target_job.job_id

    user_skill_map = build_user_skill_map(db, user.user_id)
    engine = get_matching_engine()
    ranked_matches = engine.rank_hybrid(user_skill_map)

    job_by_title = {j.title: j for j in db.query(Job).all()}
    skill_by_name = {s.skill_name: s for s in db.query(Skill).all()}

    db.query(CareerMatch).filter(
        CareerMatch.user_id == user.user_id,
        CareerMatch.profile_version == user.profile_version,
    ).delete()

    for match in ranked_matches:
        j_row = job_by_title.get(match.job_title)
        if j_row is None:
            continue
        db.add(
            CareerMatch(
                user_id=user.user_id,
                job_id=j_row.job_id,
                profile_version=user.profile_version,
                match_score=match.match_score,
                compatibility_tier=match.compatibility_tier,
                explanation_json=json.dumps(
                    {
                        "required_coverage_pct": match.required_coverage_pct,
                        "verified_confidence_pct": match.verified_confidence_pct,
                        "component_scores": match.component_scores,
                    }
                ),
            )
        )

    target_profile = job_row_to_profile(target_job)
    categories = get_skill_categories_map(db)
    gaps = analyze_skill_gaps(user_skill_map, target_profile, categories)

    db.query(SkillGap).filter(
        SkillGap.user_id == user.user_id,
        SkillGap.job_id == target_job.job_id,
        SkillGap.profile_version == user.profile_version,
    ).delete()

    for g in gaps:
        sk_row = skill_by_name.get(g.skill_name)
        if sk_row is None:
            continue
        db.add(
            SkillGap(
                user_id=user.user_id,
                job_id=target_job.job_id,
                skill_id=sk_row.skill_id,
                profile_version=user.profile_version,
                current_score=g.current_score,
                required_score=g.required_score,
                gap_score=g.gap_score,
                priority_score=g.priority_score,
                is_verified=g.is_verified,
            )
        )

    roadmap_updated = False
    if refresh_existing_roadmap:
        has_prior = (
            db.query(Roadmap.roadmap_id)
            .filter(Roadmap.user_id == user.user_id, Roadmap.target_job_id == target_job.job_id)
            .first()
        )
        if has_prior is not None:
            create_or_refresh_roadmap(db, user, target_job, gaps, skill_by_name)
            roadmap_updated = True

    db.commit()

    target_match = next((m for m in ranked_matches if m.job_title == target_job.title), None)
    alternatives = [m for m in ranked_matches if m.job_title != target_job.title]

    return {
        "profile_version": user.profile_version,
        "target_job_id": target_job.job_id,
        "target_evaluation": asdict(target_match) if target_match else None,
        "alternative_roles": [asdict(m) for m in alternatives],
        "skill_gaps": [asdict(g) for g in gaps],
        "roadmap_updated": roadmap_updated,
    }
