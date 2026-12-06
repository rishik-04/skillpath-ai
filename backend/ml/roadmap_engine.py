"""
Component 5: Personalized Learning Roadmap Engine.

Generates a prerequisite-respecting, priority-ordered learning roadmap from
identified skill gaps and curated learning resources.

Key principles:
  - Retains all target-role skills in the roadmap (including mastered skills
    with gap_score == 0, which remain visible as Completed).
  - Enforces prerequisite sequencing (e.g., Python & Statistics before ML;
    ML & Linear Algebra before Deep Learning) via topological ordering, while
    preserving existing stage_order when regenerating an existing role roadmap.
  - Uses curated, real learning resources (never LLM-invented URLs).
"""

from __future__ import annotations

from typing import Dict, List, Optional

from ml.gap_engine import SkillGapItem


def generate_learning_roadmap(
    target_job_title: str,
    gaps: List[SkillGapItem],
    skills_catalog: List[dict],
    resources_catalog: List[dict],
    existing_stage_order: Optional[Dict[str, int]] = None,
) -> List[dict]:
    """
    Order all target-role skills into a prerequisite-aware learning sequence.
    Skills with gap_score == 0 and is_verified == True remain in the roadmap
    with initial_status='completed' so progress is never lost on regeneration.
    """
    prereq_map: Dict[str, List[str]] = {
        s["skill_name"]: list(s.get("prerequisites", [])) for s in skills_catalog
    }
    resource_map: Dict[str, dict] = {r["skill_name"]: r for r in resources_catalog}

    all_skills: Dict[str, SkillGapItem] = {g.skill_name: g for g in gaps}
    if not all_skills:
        return []

    remaining = set(all_skills.keys())
    ordered_names: List[str] = []

    while remaining:
        ready = [
            name
            for name in remaining
            if all(pre not in remaining for pre in prereq_map.get(name, []))
        ]
        if not ready:
            ready = list(remaining)

        if existing_stage_order:
            ready.sort(
                key=lambda n: (
                    existing_stage_order.get(n, 10_000),
                    -all_skills[n].priority_score,
                    0 if all_skills[n].is_required else 1,
                    -all_skills[n].required_score,
                    n,
                )
            )
        else:
            ready.sort(
                key=lambda n: (
                    -all_skills[n].priority_score,
                    0 if all_skills[n].is_required else 1,
                    -all_skills[n].required_score,
                    n,
                )
            )

        chosen = ready[0]
        ordered_names.append(chosen)
        remaining.remove(chosen)

    roadmap_items: List[dict] = []
    for idx, skill_name in enumerate(ordered_names, start=1):
        gap = all_skills[skill_name]
        res_entry = resource_map.get(skill_name, {})
        unmet_prereqs = [
            p for p in prereq_map.get(skill_name, [])
            if p in all_skills and (all_skills[p].gap_score > 0 or not all_skills[p].is_verified)
        ]

        is_mastered = gap.gap_score == 0 and gap.is_verified
        if is_mastered:
            initial_status = "completed"
            action_summary = (
                f"Mastered and verified ({gap.current_score:.0f}/{int(gap.required_score)}) "
                f"for {target_job_title}."
            )
        elif gap.gap_score == 0 and not gap.is_verified:
            initial_status = "not_started"
            action_summary = (
                f"Verify your self-reported {skill_name} level ({int(gap.self_rating)}/100) "
                f"by taking the skill assessment."
            )
        else:
            initial_status = "not_started"
            action_summary = (
                f"Bridge {gap.gap_score:.0f}-point gap in {skill_name} "
                f"(current {gap.current_score:.0f} → target {int(gap.required_score)}/100) "
                f"for {target_job_title}, then retake the assessment to update your profile."
            )

        roadmap_items.append(
            {
                "stage_order": idx,
                "skill_name": skill_name,
                "category": gap.category,
                "priority_score": gap.priority_score,
                "gap_score": gap.gap_score,
                "current_score": gap.current_score,
                "required_score": gap.required_score,
                "is_required": gap.is_required,
                "is_verified": gap.is_verified,
                "initial_status": initial_status,
                "prerequisites": prereq_map.get(skill_name, []),
                "blocking_prerequisites": unmet_prereqs,
                "action_summary": action_summary,
                "milestone_project": res_entry.get(
                    "milestone_project",
                    f"Build a focused portfolio mini-project demonstrating {skill_name} best practices.",
                ),
                "resources": res_entry.get("resources", []),
                "reassessment_required": True,
            }
        )

    return roadmap_items
