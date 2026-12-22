"""Skill assessment routes: dynamic stratified sampling, grading, and retake analytics."""

from __future__ import annotations

import json
import random
from collections import defaultdict
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Assessment, AssessmentResult, Question, Skill, User, UserSkill
from app.schemas import AssessmentStartRequest, AssessmentSubmitRequest
from app.security import get_current_user
from app.services.career_sync import evaluate_and_persist_career
from ml.gap_engine import compute_final_proficiency

router = APIRouter(prefix="/api/assessment", tags=["assessment"])
_RNG = random.SystemRandom()


def _select_dynamic_questions(
    candidates: List[Question],
    target_count: int,
    recent_ids_ordered: List[int],
) -> List[Question]:
    """
    Select `target_count` questions maximizing:
      1. Novelty: avoid questions attempted in recent retakes
      2. Topic coverage: round-robin across topics so every attempt spans all topics
      3. Difficulty balance: distribute across Beginner / Intermediate / Advanced
    """
    if len(candidates) <= target_count:
        shuffled = list(candidates)
        _RNG.shuffle(shuffled)
        return shuffled

    recent_rank = {qid: idx for idx, qid in enumerate(recent_ids_ordered)}
    recent_set = set(recent_ids_ordered)

    fresh_by_topic: Dict[str, List[Question]] = defaultdict(list)
    seen_by_topic: Dict[str, List[Question]] = defaultdict(list)

    for q in candidates:
        if q.question_id in recent_set:
            seen_by_topic[q.topic].append(q)
        else:
            fresh_by_topic[q.topic].append(q)

    # Shuffle fresh pools internally, preserving difficulty diversity via interleaved ordering
    def _interleave_by_difficulty(q_list: List[Question]) -> List[Question]:
        buckets = defaultdict(list)
        for q in q_list:
            buckets[q.difficulty].append(q)
        for b in buckets.values():
            _RNG.shuffle(b)
        diff_order = ["Beginner", "Intermediate", "Advanced"]
        _RNG.shuffle(diff_order)
        out: List[Question] = []
        while any(buckets[d] for d in buckets):
            for d in list(buckets.keys()):
                if buckets[d]:
                    out.append(buckets[d].pop())
        return out

    for topic in list(fresh_by_topic.keys()):
        fresh_by_topic[topic] = _interleave_by_difficulty(fresh_by_topic[topic])

    # Sort seen questions so least-recently-seen appear first (highest recent_rank index)
    for topic in list(seen_by_topic.keys()):
        seen_by_topic[topic].sort(key=lambda q: -recent_rank.get(q.question_id, 999999))

    all_topics = sorted({q.topic for q in candidates})
    _RNG.shuffle(all_topics)

    selected: List[Question] = []
    selected_ids = set()

    # Pass 1: Round-robin across topics using fresh (unattempted) questions
    while len(selected) < target_count and any(fresh_by_topic[t] for t in all_topics):
        for topic in all_topics:
            if len(selected) >= target_count:
                break
            if fresh_by_topic[topic]:
                q = fresh_by_topic[topic].pop(0)
                if q.question_id not in selected_ids:
                    selected.append(q)
                    selected_ids.add(q.question_id)

    # Pass 2: If fresh pool exhausted, fill remaining slots round-robin with least-recently-seen
    while len(selected) < target_count and any(seen_by_topic[t] for t in all_topics):
        for topic in all_topics:
            if len(selected) >= target_count:
                break
            if seen_by_topic[topic]:
                q = seen_by_topic[topic].pop(0)
                if q.question_id not in selected_ids:
                    selected.append(q)
                    selected_ids.add(q.question_id)

    _RNG.shuffle(selected)
    return selected


def _compute_topic_analytics(feedback: List[dict]) -> dict:
    topic_stats = defaultdict(lambda: {"correct": 0, "total": 0})
    for item in feedback:
        topic = item.get("topic") or "Core Fundamentals"
        topic_stats[topic]["total"] += 1
        if item.get("is_correct"):
            topic_stats[topic]["correct"] += 1

    breakdown = []
    for topic, counts in topic_stats.items():
        acc = round((counts["correct"] / counts["total"]) * 100.0, 1) if counts["total"] else 0.0
        breakdown.append(
            {
                "topic": topic,
                "correct": counts["correct"],
                "total": counts["total"],
                "accuracy": acc,
            }
        )

    breakdown.sort(key=lambda t: (-t["accuracy"], -t["total"], t["topic"]))
    strongest = [t for t in breakdown if t["accuracy"] >= 70.0][:3]
    if not strongest and breakdown:
        strongest = breakdown[:2]

    weakest = sorted(breakdown, key=lambda t: (t["accuracy"], -t["total"], t["topic"]))
    weakest = [t for t in weakest if t["accuracy"] < 70.0][:3]

    return {
        "topic_breakdown": breakdown,
        "strongest_topics": strongest,
        "weakest_topics": weakest,
    }


@router.post("/start")
def start_assessment(
    payload: AssessmentStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    skill = db.query(Skill).filter(Skill.skill_id == payload.skill_id).first()
    if skill is None:
        raise HTTPException(status_code=404, detail="Skill not found")

    assessment = db.query(Assessment).filter(Assessment.skill_id == payload.skill_id).first()
    if assessment is None:
        raise HTTPException(
            status_code=404,
            detail=f"No assessment bank is currently available for {skill.skill_name}.",
        )

    q_query = db.query(Question).filter(Question.assessment_id == assessment.assessment_id)
    all_questions = q_query.all()
    if payload.difficulty and payload.difficulty.lower() != "mixed":
        filtered = [q for q in all_questions if q.difficulty.lower() == payload.difficulty.lower()]
        candidates = filtered if filtered else all_questions
    else:
        candidates = all_questions

    # Look up prior attempts for this user & skill so we avoid repeating recent questions
    prior_results = (
        db.query(AssessmentResult)
        .filter(
            AssessmentResult.user_id == current_user.user_id,
            AssessmentResult.skill_id == payload.skill_id,
        )
        .order_by(AssessmentResult.attempt_number.desc(), AssessmentResult.taken_at.desc())
        .all()
    )
    recent_ids_ordered: List[int] = []
    for res in prior_results:
        q_ids = json.loads(res.question_ids_json or "[]")
        if not q_ids and res.details_json:
            q_ids = [d.get("question_id") for d in json.loads(res.details_json) if d.get("question_id")]
        for qid in q_ids:
            if qid not in recent_ids_ordered:
                recent_ids_ordered.append(qid)

    target_count = min(assessment.questions_per_attempt or 15, len(candidates))
    chosen = _select_dynamic_questions(candidates, target_count, recent_ids_ordered)
    fresh_count = sum(1 for q in chosen if q.question_id not in set(recent_ids_ordered))

    return {
        "assessment_id": assessment.assessment_id,
        "skill_id": skill.skill_id,
        "skill_name": skill.skill_name,
        "difficulty": payload.difficulty,
        "title": assessment.title,
        "time_limit_minutes": assessment.time_limit_minutes,
        "bank_size": len(all_questions),
        "attempt_number": len(prior_results) + 1,
        "fresh_question_count": fresh_count,
        "topics_covered": sorted({q.topic for q in chosen}),
        "questions": [
            {
                "question_id": q.question_id,
                "topic": q.topic,
                "difficulty": q.difficulty,
                "question_type": q.question_type,
                "question_text": q.question_text,
                "code_snippet": q.code_snippet,
                "options": json.loads(q.options_json),
            }
            for q in chosen
        ],
    }


@router.post("/submit")
def submit_assessment(
    payload: AssessmentSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Grade attempt, store separate AssessmentResult with topic analytics,
    update verified proficiency via S_final = 0.30*S_self + 0.70*S_test,
    and automatically recalculate skill gaps & roadmap for the new profile_version.
    """
    skill = db.query(Skill).filter(Skill.skill_id == payload.skill_id).first()
    if skill is None:
        raise HTTPException(status_code=404, detail="Skill not found")

    if not payload.answers:
        raise HTTPException(status_code=400, detail="At least one answer is required")

    q_ids = [ans.question_id for ans in payload.answers]
    questions = db.query(Question).filter(Question.question_id.in_(q_ids)).all()
    q_map = {q.question_id: q for q in questions}

    correct_count = 0
    feedback = []
    for ans in payload.answers:
        q = q_map.get(ans.question_id)
        if q is None:
            continue
        is_correct = ans.selected_answer.strip() == q.correct_answer.strip()
        if is_correct:
            correct_count += 1
        feedback.append(
            {
                "question_id": q.question_id,
                "topic": q.topic,
                "difficulty": q.difficulty,
                "question_type": q.question_type,
                "question_text": q.question_text,
                "selected_answer": ans.selected_answer,
                "correct_answer": q.correct_answer,
                "is_correct": is_correct,
                "explanation": q.explanation,
            }
        )

    total = len(feedback)
    if total == 0:
        raise HTTPException(status_code=400, detail="No valid questions found in submission")

    incorrect_count = total - correct_count
    test_score = round((correct_count / total) * 100.0, 2)
    topic_analytics = _compute_topic_analytics(feedback)

    prior_attempts = (
        db.query(AssessmentResult)
        .filter(
            AssessmentResult.user_id == current_user.user_id,
            AssessmentResult.skill_id == payload.skill_id,
        )
        .order_by(AssessmentResult.taken_at.asc(), AssessmentResult.result_id.asc())
        .all()
    )
    attempt_number = len(prior_attempts) + 1
    previous_score: Optional[float] = prior_attempts[-1].score if prior_attempts else None

    improvement_points: Optional[float] = None
    improvement_pct: Optional[float] = None
    if previous_score is not None:
        improvement_points = round(test_score - previous_score, 2)
        if previous_score > 0:
            improvement_pct = round(((test_score - previous_score) / previous_score) * 100.0, 1)
        elif test_score > 0:
            improvement_pct = 100.0
        else:
            improvement_pct = 0.0

    result_row = AssessmentResult(
        user_id=current_user.user_id,
        assessment_id=payload.assessment_id,
        skill_id=payload.skill_id,
        attempt_number=attempt_number,
        difficulty=payload.difficulty,
        score=test_score,
        total_questions=total,
        correct_count=correct_count,
        question_ids_json=json.dumps([item["question_id"] for item in feedback]),
        topic_breakdown_json=json.dumps(topic_analytics),
        details_json=json.dumps(feedback),
    )
    db.add(result_row)

    # Update user_skills without overwriting self_rating
    user_skill = (
        db.query(UserSkill)
        .filter(UserSkill.user_id == current_user.user_id, UserSkill.skill_id == payload.skill_id)
        .first()
    )
    previous_final = user_skill.final_score if user_skill else 0.0
    if user_skill is None:
        self_rating = 50.0
        final_score = compute_final_proficiency(self_rating, test_score)
        user_skill = UserSkill(
            user_id=current_user.user_id,
            skill_id=payload.skill_id,
            self_rating=self_rating,
            verified_score=test_score,
            final_score=final_score,
            is_verified=True,
            project_experience="",
            source="test",
        )
        db.add(user_skill)
    else:
        self_rating = user_skill.self_rating
        user_skill.verified_score = test_score
        user_skill.is_verified = True
        final_score = compute_final_proficiency(self_rating, test_score)
        user_skill.final_score = final_score
        user_skill.source = "test"

    current_user.profile_version += 1
    db.commit()

    # Automatically recalculate career compatibility, skill gaps, and active roadmap
    career_sync = evaluate_and_persist_career(
        db=db,
        user=current_user,
        target_job_id=current_user.target_job_id,
        refresh_existing_roadmap=True,
    )

    attempt_series = [
        {"attempt_number": idx + 1, "score": r.score, "taken_at": r.taken_at.isoformat() if r.taken_at else None}
        for idx, r in enumerate(prior_attempts)
    ] + [
        {"attempt_number": attempt_number, "score": test_score, "taken_at": result_row.taken_at.isoformat() if result_row.taken_at else None}
    ]

    return {
        "skill_id": skill.skill_id,
        "skill_name": skill.skill_name,
        "attempt_number": attempt_number,
        "correct_count": correct_count,
        "incorrect_count": incorrect_count,
        "total_questions": total,
        "previous_score": previous_score,
        "test_score": test_score,
        "improvement_points": improvement_points,
        "improvement_pct": improvement_pct,
        "self_rating": self_rating,
        "previous_final_score": previous_final,
        "final_score": final_score,
        "delta": round(final_score - previous_final, 2),
        "formula": f"0.30 * {self_rating:.0f} + 0.70 * {test_score:.1f} = {final_score:.1f}",
        "profile_version": current_user.profile_version,
        "topic_breakdown": topic_analytics["topic_breakdown"],
        "strongest_topics": topic_analytics["strongest_topics"],
        "weakest_topics": topic_analytics["weakest_topics"],
        "attempt_series": attempt_series,
        "updated_career_summary": {
            "target_job_title": career_sync["target_evaluation"]["job_title"] if career_sync and career_sync.get("target_evaluation") else None,
            "target_match_score": career_sync["target_evaluation"]["match_score"] if career_sync and career_sync.get("target_evaluation") else None,
            "roadmap_updated": career_sync.get("roadmap_updated", False) if career_sync else False,
        },
        "feedback": feedback,
    }


@router.get("/history")
def assessment_history(
    skill_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(AssessmentResult)
        .options(joinedload(AssessmentResult.skill))
        .filter(AssessmentResult.user_id == current_user.user_id)
    )
    if skill_id is not None:
        query = query.filter(AssessmentResult.skill_id == skill_id)

    rows = query.order_by(AssessmentResult.taken_at.asc(), AssessmentResult.result_id.asc()).all()

    prev_by_skill: Dict[int, float] = {}
    seq_by_skill: Dict[int, int] = {}
    enriched = []
    for r in rows:
        seq_by_skill[r.skill_id] = seq_by_skill.get(r.skill_id, 0) + 1
        attempt_num = seq_by_skill[r.skill_id]
        prev_score = prev_by_skill.get(r.skill_id)
        imp_pts = round(r.score - prev_score, 2) if prev_score is not None else None
        prev_by_skill[r.skill_id] = r.score
        topic_data = json.loads(r.topic_breakdown_json or "{}")
        enriched.append(
            {
                "result_id": r.result_id,
                "skill_id": r.skill_id,
                "skill_name": r.skill.skill_name,
                "attempt_number": attempt_num,
                "difficulty": r.difficulty,
                "score": r.score,
                "previous_score": prev_score,
                "improvement_points": imp_pts,
                "correct_count": r.correct_count,
                "incorrect_count": r.total_questions - r.correct_count,
                "total_questions": r.total_questions,
                "strongest_topics": topic_data.get("strongest_topics", []),
                "weakest_topics": topic_data.get("weakest_topics", []),
                "topic_breakdown": topic_data.get("topic_breakdown", []),
                "taken_at": r.taken_at.isoformat() if r.taken_at else None,
            }
        )

    enriched.reverse()
    return enriched


@router.get("/analytics")
def assessment_analytics(
    skill_id: int = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return cumulative attempt progression and topic mastery analytics for a skill."""
    skill = db.query(Skill).filter(Skill.skill_id == skill_id).first()
    if skill is None:
        raise HTTPException(status_code=404, detail="Skill not found")

    rows = (
        db.query(AssessmentResult)
        .filter(
            AssessmentResult.user_id == current_user.user_id,
            AssessmentResult.skill_id == skill_id,
        )
        .order_by(AssessmentResult.taken_at.asc(), AssessmentResult.result_id.asc())
        .all()
    )
    user_skill = (
        db.query(UserSkill)
        .filter(UserSkill.user_id == current_user.user_id, UserSkill.skill_id == skill_id)
        .first()
    )

    cumulative_topics = defaultdict(lambda: {"correct": 0, "total": 0})
    attempts = []
    for idx, r in enumerate(rows):
        prev = rows[idx - 1].score if idx > 0 else None
        imp_pts = round(r.score - prev, 2) if prev is not None else None
        imp_pct = (
            round(((r.score - prev) / prev) * 100.0, 1)
            if prev is not None and prev > 0
            else (100.0 if prev == 0 and r.score > 0 else None)
        )
        attempts.append(
            {
                "attempt_number": idx + 1,
                "score": r.score,
                "previous_score": prev,
                "improvement_points": imp_pts,
                "improvement_pct": imp_pct,
                "correct_count": r.correct_count,
                "incorrect_count": r.total_questions - r.correct_count,
                "total_questions": r.total_questions,
                "taken_at": r.taken_at.isoformat() if r.taken_at else None,
            }
        )
        for item in json.loads(r.details_json or "[]"):
            t = item.get("topic") or "Core Fundamentals"
            cumulative_topics[t]["total"] += 1
            if item.get("is_correct"):
                cumulative_topics[t]["correct"] += 1

    topic_summary = [
        {
            "topic": t,
            "correct": c["correct"],
            "total": c["total"],
            "accuracy": round((c["correct"] / c["total"]) * 100.0, 1) if c["total"] else 0.0,
        }
        for t, c in cumulative_topics.items()
    ]
    topic_summary.sort(key=lambda x: (-x["accuracy"], -x["total"], x["topic"]))

    return {
        "skill_id": skill_id,
        "skill_name": skill.skill_name,
        "total_attempts": len(attempts),
        "verified_proficiency": user_skill.final_score if user_skill else 0.0,
        "verified_test_score": user_skill.verified_score if user_skill else None,
        "self_rating": user_skill.self_rating if user_skill else 0.0,
        "attempts": attempts,
        "strongest_topics": [t for t in topic_summary if t["accuracy"] >= 70.0][:4],
        "weakest_topics": [t for t in sorted(topic_summary, key=lambda x: (x["accuracy"], x["topic"])) if t["accuracy"] < 70.0][:4],
        "topic_breakdown": topic_summary,
    }
