"""
Component 3: Skill Gap Recommendation Engine.

Computes skill gaps and learning priority scores strictly from verified and
self-reported proficiency values against curated job requirements:
    Gap_i = max(0, Required_i - Current_i)
    Priority_i = Gap_i * Importance_i

Crucially, an unverified skill (no test attempted) is NOT automatically treated
as zero knowledge; its self-reported score is preserved with an `is_verified=False`
flag and a recommendation to verify via assessment.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass
class SkillGapItem:
    skill_name: str
    category: str
    current_score: float
    self_rating: float
    verified_score: float | None
    is_verified: bool
    required_score: float
    importance: float
    is_required: bool
    gap_score: float
    priority_score: float
    status: str  # "met", "weak", "missing", "unverified_claim"
    recommendation: str


def compute_final_proficiency(self_rating: float, verified_score: float | None) -> float:
    """
    Combine self-assessment and objective skill assessment:
        S_final = 0.30 * S_self + 0.70 * S_test
    If no test has been attempted yet, return self_rating (marked unverified elsewhere)
    so unattempted skills are not artificially zeroed out.
    """
    if verified_score is None:
        return round(float(self_rating), 2)
    return round(0.30 * float(self_rating) + 0.70 * float(verified_score), 2)


def analyze_skill_gaps(
    user_skill_map: Dict[str, dict],
    job_profile: dict,
    skill_categories: Dict[str, str],
) -> List[SkillGapItem]:
    """
    Compare a student's skill profile against a target job's requirements.

    user_skill_map maps skill_name -> {
        "self_rating": float,
        "verified_score": float | None,
        "final_score": float,
        "is_verified": bool,
    }
    """
    gaps: List[SkillGapItem] = []

    for req in job_profile["skills"]:
        skill_name = req["skill_name"]
        required_level = float(req["required_level"])
        importance = float(req["importance"])
        is_required = bool(req.get("is_required", True))

        user_entry = user_skill_map.get(skill_name)
        if user_entry is None:
            self_rating = 0.0
            verified_score = None
            current_score = 0.0
            is_verified = False
        else:
            self_rating = float(user_entry.get("self_rating", 0.0))
            verified_score = user_entry.get("verified_score")
            if verified_score is not None:
                verified_score = float(verified_score)
            is_verified = bool(user_entry.get("is_verified", verified_score is not None))
            current_score = float(
                user_entry.get("final_score", compute_final_proficiency(self_rating, verified_score))
            )

        gap_score = round(max(0.0, required_level - current_score), 2)
        priority_score = round(gap_score * importance, 2)

        if current_score == 0.0 and not is_verified:
            status = "missing"
            recommendation = (
                f"Not yet started. Take the baseline test if you already have exposure, "
                f"or start learning {skill_name} toward target {int(required_level)}/100."
            )
        elif not is_verified and gap_score == 0.0:
            status = "unverified_claim"
            recommendation = (
                f"Self-reported {int(self_rating)}/100 meets the {int(required_level)}/100 target, "
                f"but remains unverified. Complete a skill assessment to confirm readiness."
            )
        elif gap_score == 0.0:
            status = "met"
            recommendation = f"Verified readiness ({current_score:.0f}/{int(required_level)})."
        elif not is_verified:
            status = "unverified_claim"
            recommendation = (
                f"Unverified self-rating ({int(self_rating)}/100) vs. target {int(required_level)}/100. "
                f"Verify your level with an assessment and bridge the remaining {gap_score:.0f}-point gap."
            )
        else:
            status = "weak"
            recommendation = (
                f"Verified score is {current_score:.0f}/100 (target {int(required_level)}/100). "
                f"Focus on closing the {gap_score:.0f}-point gap and retake the assessment."
            )

        gaps.append(
            SkillGapItem(
                skill_name=skill_name,
                category=skill_categories.get(skill_name, "General"),
                current_score=round(current_score, 2),
                self_rating=round(self_rating, 2),
                verified_score=verified_score,
                is_verified=is_verified,
                required_score=required_level,
                importance=importance,
                is_required=is_required,
                gap_score=gap_score,
                priority_score=priority_score,
                status=status,
                recommendation=recommendation,
            )
        )

    gaps.sort(key=lambda g: (-g.priority_score, 0 if g.is_required else 1, g.skill_name))
    return gaps
