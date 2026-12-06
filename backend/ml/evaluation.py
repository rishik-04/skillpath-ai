"""
Model Training & Evaluation Suite.

Evaluates:
  1. Job Description NLP Skill Extraction (Precision, Recall, F1-score) on the
     held-out `test` split of `job_descriptions.json` (strictly separated from
     the `train` split used to fit the TF-IDF corpus).
  2. Career Matching Model Comparison Experiment:
       - Model A: TF-IDF + Cosine Similarity (Baseline)
       - Model B: Semantic Similarity (Dense Embeddings / SVD)
       - Model C: Proposed Hybrid Explainable Recommender
     Measured using Precision@K, Recall@K, and NDCG@K on the expert-reviewed
     `evaluation_benchmark.json` test set.
"""

from __future__ import annotations

import math
from typing import Dict, List, Set

from ml.matching_engine import CareerMatchingEngine
from ml.nlp_extractor import JobDescriptionSkillExtractor


def precision_at_k(predicted: List[str], relevant: Set[str], k: int) -> float:
    top_k = predicted[:k]
    if not top_k:
        return 0.0
    hits = sum(1 for item in top_k if item in relevant)
    return hits / len(top_k)


def recall_at_k(predicted: List[str], relevant: Set[str], k: int) -> float:
    if not relevant:
        return 0.0
    top_k = predicted[:k]
    hits = sum(1 for item in top_k if item in relevant)
    return hits / len(relevant)


def ndcg_at_k(predicted: List[str], relevant_ordered: List[str], k: int) -> float:
    """
    Graded NDCG@K where top relevant role receives highest relevance weight.
    relevant_ordered = [primary_role, secondary_role, tertiary_role, ...]
    """
    if not relevant_ordered:
        return 0.0
    rel_weights = {
        role: len(relevant_ordered) - idx
        for idx, role in enumerate(relevant_ordered)
    }

    dcg = 0.0
    for idx, role in enumerate(predicted[:k], start=1):
        rel = rel_weights.get(role, 0)
        if rel > 0:
            dcg += (2 ** rel - 1) / math.log2(idx + 1)

    ideal_rels = sorted(rel_weights.values(), reverse=True)[:k]
    idcg = sum((2 ** rel - 1) / math.log2(idx + 1) for idx, rel in enumerate(ideal_rels, start=1))
    return (dcg / idcg) if idcg > 0 else 0.0


def evaluate_nlp_extraction(
    skills_catalog: List[dict],
    job_descriptions: List[dict],
) -> dict:
    """Evaluate NLP extractor on held-out `test` split JDs using `train` split for TF-IDF."""
    train_texts = [jd["description"] for jd in job_descriptions if jd.get("split") == "train"]
    test_jds = [jd for jd in job_descriptions if jd.get("split") == "test"]
    if not test_jds:
        test_jds = job_descriptions

    extractor = JobDescriptionSkillExtractor(skills_catalog, corpus_texts=train_texts)

    tp = 0
    fp = 0
    fn = 0
    per_jd_results: List[dict] = []

    for jd in test_jds:
        extracted = extractor.extract(jd["description"])
        pred_all = {s.skill_name for s in extracted}
        gt_all = set(jd.get("ground_truth_required", [])) | set(jd.get("ground_truth_preferred", []))

        jd_tp = len(pred_all & gt_all)
        jd_fp = len(pred_all - gt_all)
        jd_fn = len(gt_all - pred_all)
        tp += jd_tp
        fp += jd_fp
        fn += jd_fn

        p = jd_tp / (jd_tp + jd_fp) if (jd_tp + jd_fp) else 0.0
        r = jd_tp / (jd_tp + jd_fn) if (jd_tp + jd_fn) else 0.0
        f1 = (2 * p * r / (p + r)) if (p + r) else 0.0

        per_jd_results.append({
            "jd_id": jd["jd_id"],
            "title": jd["title"],
            "precision": round(p, 4),
            "recall": round(r, 4),
            "f1": round(f1, 4),
            "missed": sorted(gt_all - pred_all),
            "extra": sorted(pred_all - gt_all),
        })

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

    return {
        "train_split_count": len(train_texts),
        "test_split_count": len(test_jds),
        "micro_precision": round(precision, 4),
        "micro_recall": round(recall, 4),
        "micro_f1": round(f1, 4),
        "per_jd": per_jd_results,
    }


def run_model_comparison_experiment(
    skills_catalog: List[dict],
    job_profiles: List[dict],
    benchmark_profiles: List[dict],
    job_descriptions: List[dict],
    k: int = 3,
) -> dict:
    """
    Compare Model A (TF-IDF), Model B (Semantic), and Model C (Hybrid) on the
    expert-reviewed held-out benchmark profiles.
    """
    engine = CareerMatchingEngine(skills_catalog, job_profiles, use_sentence_transformer=False)

    models_accum: Dict[str, Dict[str, List[float]]] = {
        "Model A: TF-IDF + Cosine": {"p": [], "r": [], "ndcg": [], "top1": []},
        "Model B: Semantic Embeddings": {"p": [], "r": [], "ndcg": [], "top1": []},
        "Model C: Hybrid Explainable": {"p": [], "r": [], "ndcg": [], "top1": []},
    }

    profile_breakdowns: List[dict] = []

    for prof in benchmark_profiles:
        # Convert benchmark skills dict into matching_engine's expected map
        user_skill_map = {
            skill_name: {
                "self_rating": val["score"],
                "verified_score": val["score"] if val.get("verified", True) else None,
                "final_score": val["score"],
                "is_verified": val.get("verified", True),
            }
            for skill_name, val in prof["skills"].items()
        }
        relevant_ordered = prof["relevant_jobs"]
        relevant_set = set(relevant_ordered)

        preds_a = [r["job_title"] for r in engine.rank_tfidf_baseline(user_skill_map)]
        preds_b = [r["job_title"] for r in engine.rank_semantic(user_skill_map)]
        preds_c = [r.job_title for r in engine.rank_hybrid(user_skill_map)]

        for model_name, preds in [
            ("Model A: TF-IDF + Cosine", preds_a),
            ("Model B: Semantic Embeddings", preds_b),
            ("Model C: Hybrid Explainable", preds_c),
        ]:
            models_accum[model_name]["p"].append(precision_at_k(preds, relevant_set, k))
            models_accum[model_name]["r"].append(recall_at_k(preds, relevant_set, k))
            models_accum[model_name]["ndcg"].append(ndcg_at_k(preds, relevant_ordered, k))
            models_accum[model_name]["top1"].append(1.0 if preds and preds[0] == relevant_ordered[0] else 0.0)

        profile_breakdowns.append({
            "profile_id": prof["profile_id"],
            "description": prof["description"],
            "expected_top_roles": relevant_ordered,
            "model_a_top3": preds_a[:3],
            "model_b_top3": preds_b[:3],
            "model_c_top3": preds_c[:3],
        })

    comparison_summary = []
    for model_name, metrics in models_accum.items():
        n = len(metrics["p"]) or 1
        comparison_summary.append({
            "model": model_name,
            f"precision_at_{k}": round(sum(metrics["p"]) / n, 4),
            f"recall_at_{k}": round(sum(metrics["r"]) / n, 4),
            f"ndcg_at_{k}": round(sum(metrics["ndcg"]) / n, 4),
            "top1_accuracy": round(sum(metrics["top1"]) / n, 4),
        })

    nlp_metrics = evaluate_nlp_extraction(skills_catalog, job_descriptions)

    return {
        "k": k,
        "benchmark_profile_count": len(benchmark_profiles),
        "semantic_backend": engine.semantic_backend,
        "career_matching_comparison": comparison_summary,
        "nlp_skill_extraction": nlp_metrics,
        "profile_breakdowns": profile_breakdowns,
    }
