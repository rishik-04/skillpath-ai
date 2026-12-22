"""
Components 2 & 4: Career Matching & Current Job Eligibility Engine.

Implements three recommendation models for rigorous evaluation & comparison:
  - Model A (Baseline): TF-IDF + Cosine Similarity on skill text profiles
  - Model B (Semantic): Dense semantic embedding similarity (Sentence Transformers
    if available locally, otherwise scikit-learn TruncatedSVD semantic space over
    char/word n-grams so evaluation runs deterministically offline)
  - Model C (Proposed Hybrid): Weighted proficiency cosine similarity +
    required-skill attainment + assessment verification confidence, producing
    transparent, explainable compatibility scores.

Design guarantees:
  1. Never uses personal or demographic attributes (name, gender, age, location).
  2. Presents compatibility as readiness against technical skill requirements—NOT
     a hiring guarantee—and surfaces education/experience expectations separately.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize

try:
    from sentence_transformers import SentenceTransformer
    _HAS_ST = True
except Exception:
    SentenceTransformer = None  # type: ignore
    _HAS_ST = False


@dataclass
class CareerMatchResult:
    job_title: str
    category: str
    match_score: float  # 0 to 100
    compatibility_tier: str
    required_coverage_pct: float
    verified_confidence_pct: float
    matched_skills: List[dict]
    missing_or_weak_skills: List[dict]
    education_req: str
    experience_level: str
    alternative_roles: List[str]
    disclaimer: str
    component_scores: dict


def _compatibility_tier(score: float, required_coverage: float) -> str:
    if score >= 78 and required_coverage >= 75:
        return "Strong compatibility"
    if score >= 60 and required_coverage >= 55:
        return "Good compatibility"
    if score >= 42:
        return "Needs improvement"
    return "Significant skill gaps"


class CareerMatchingEngine:
    """Computes career match rankings across all curated job roles."""

    def __init__(self, skills_catalog: List[dict], job_profiles: List[dict], use_sentence_transformer: bool = False):
        self.skills_catalog = skills_catalog
        self.job_profiles = job_profiles
        self.skill_names = [s["skill_name"] for s in skills_catalog]
        self.skill_index = {name: idx for idx, name in enumerate(self.skill_names)}
        self.skill_meta = {s["skill_name"]: s for s in skills_catalog}

        # Build job text representations for Model A & Model B
        self.job_texts = [self._job_to_text(job) for job in job_profiles]

        # Model A: TF-IDF vectorizer over job + skill taxonomy vocabulary
        corpus = self.job_texts + [
            f"{s['skill_name']} {s['category']} {' '.join(s.get('aliases', []))}"
            for s in skills_catalog
        ]
        self.tfidf = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        self.tfidf.fit(corpus)
        self.job_tfidf_matrix = self.tfidf.transform(self.job_texts)

        # Model B: Semantic space (SentenceTransformer optional, LSI SVD fallback)
        self.st_model = None
        self.semantic_backend = "lsi-char-word-svd"
        if use_sentence_transformer and _HAS_ST:
            try:
                self.st_model = SentenceTransformer("all-MiniLM-L6-v2")
                self.job_semantic_matrix = self.st_model.encode(self.job_texts, normalize_embeddings=True)
                self.semantic_backend = "sentence-transformers/all-MiniLM-L6-v2"
            except Exception:
                self.st_model = None

        if self.st_model is None:
            self.semantic_vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1)
            sem_corpus = self.semantic_vectorizer.fit_transform(corpus)
            n_comp = max(2, min(24, sem_corpus.shape[0] - 1, sem_corpus.shape[1] - 1))
            self.svd = TruncatedSVD(n_components=n_comp, random_state=42)
            self.svd.fit(sem_corpus)
            job_sem_raw = self.semantic_vectorizer.transform(self.job_texts)
            self.job_semantic_matrix = normalize(self.svd.transform(job_sem_raw))

    @staticmethod
    def _job_to_text(job: dict) -> str:
        parts = [job["title"], job["category"], job.get("description", "")]
        for sk in job["skills"]:
            repeat = 3 if sk.get("is_required", True) else 1
            parts.extend([sk["skill_name"]] * repeat)
        return " ".join(parts)

    def _user_to_text(self, user_skill_map: Dict[str, dict]) -> str:
        tokens: List[str] = []
        for skill_name, entry in user_skill_map.items():
            score = float(entry.get("final_score", entry.get("self_rating", 0)))
            if score <= 0:
                continue
            repeat = max(1, int(round(score / 25.0)))
            meta = self.skill_meta.get(skill_name, {})
            aliases = " ".join(meta.get("aliases", [])[:2])
            for _ in range(repeat):
                tokens.append(f"{skill_name} {meta.get('category', '')} {aliases}".strip())
        return " ".join(tokens) if tokens else "no technical skills"

    def rank_tfidf_baseline(self, user_skill_map: Dict[str, dict]) -> List[dict]:
        """Model A: TF-IDF + Cosine Similarity baseline."""
        user_vec = self.tfidf.transform([self._user_to_text(user_skill_map)])
        sims = cosine_similarity(user_vec, self.job_tfidf_matrix)[0]
        ranked = [
            {"job_title": job["title"], "score": round(float(sim) * 100, 2)}
            for job, sim in zip(self.job_profiles, sims)
        ]
        ranked.sort(key=lambda x: -x["score"])
        return ranked

    def rank_semantic(self, user_skill_map: Dict[str, dict]) -> List[dict]:
        """Model B: Dense semantic embedding cosine similarity."""
        user_text = self._user_to_text(user_skill_map)
        if self.st_model is not None:
            u_emb = self.st_model.encode([user_text], normalize_embeddings=True)
        else:
            u_raw = self.semantic_vectorizer.transform([user_text])
            u_emb = normalize(self.svd.transform(u_raw))
        sims = cosine_similarity(u_emb, self.job_semantic_matrix)[0]
        ranked = [
            {"job_title": job["title"], "score": round(max(0.0, float(sim)) * 100, 2)}
            for job, sim in zip(self.job_profiles, sims)
        ]
        ranked.sort(key=lambda x: -x["score"])
        return ranked

    def _semantic_pair_map(self, user_skill_map: Dict[str, dict]) -> Dict[str, float]:
        """Semantic similarity between user profile text and each job profile."""
        has_active = any(
            float(entry.get("final_score", entry.get("self_rating", 0))) > 0
            for entry in user_skill_map.values()
        )
        if not has_active:
            return {job["title"]: 0.0 for job in self.job_profiles}

        user_text = self._user_to_text(user_skill_map)
        if self.st_model is not None:
            u_emb = self.st_model.encode([user_text], normalize_embeddings=True)
        else:
            u_raw = self.semantic_vectorizer.transform([user_text])
            u_emb = normalize(self.svd.transform(u_raw))
        sims = cosine_similarity(u_emb, self.job_semantic_matrix)[0]
        return {job["title"]: max(0.0, float(sim)) for job, sim in zip(self.job_profiles, sims)}

    def evaluate_job_hybrid(
        self,
        user_skill_map: Dict[str, dict],
        job: dict,
        semantic_sim: Optional[float] = None,
    ) -> CareerMatchResult:
        """
        Model C (Hybrid Explainable Recommendation):
        Combines:
          1. Weighted skill-proficiency attainment across required & preferred skills (55%)
          2. Weighted vector cosine similarity on canonical skill vectors (25%)
          3. Semantic profile alignment (10%)
          4. Verification confidence bonus/penalty factor (10%)
        """
        if semantic_sim is None:
            semantic_sim = self._semantic_pair_map(user_skill_map).get(job["title"], 0.0)

        n_skills = len(self.skill_names)
        u_vec = np.zeros(n_skills, dtype=float)
        j_vec = np.zeros(n_skills, dtype=float)

        # Populate user vector for cosine similarity (weighted by confidence)
        for skill_name, entry in user_skill_map.items():
            idx = self.skill_index.get(skill_name)
            if idx is None:
                continue
            final_score = float(entry.get("final_score", entry.get("self_rating", 0)))
            is_verified = bool(entry.get("is_verified", False))
            conf_mult = 1.0 if is_verified else 0.80
            u_vec[idx] = (final_score / 100.0) * conf_mult

        total_weight = 0.0
        weighted_attainment = 0.0
        required_weight = 0.0
        required_attainment = 0.0
        verified_weight = 0.0

        matched_skills: List[dict] = []
        missing_or_weak: List[dict] = []

        for req in job["skills"]:
            s_name = req["skill_name"]
            req_level = float(req["required_level"])
            importance = float(req["importance"])
            is_required = bool(req.get("is_required", True))
            role_weight = importance * (1.25 if is_required else 0.75)

            idx = self.skill_index.get(s_name)
            if idx is not None:
                j_vec[idx] = (req_level / 100.0) * role_weight

            u_entry = user_skill_map.get(s_name, {})
            current_score = float(u_entry.get("final_score", u_entry.get("self_rating", 0.0)))
            is_verified = bool(u_entry.get("is_verified", False))

            # Attainment capped at 1.0 (exceeding requirement doesn't inflate missing skills)
            raw_ratio = min(1.0, current_score / req_level) if req_level > 0 else 1.0
            # Unverified self-ratings get a 0.85 confidence discount so tested skills rank higher
            effective_ratio = raw_ratio * (1.0 if is_verified else 0.85)

            total_weight += role_weight
            weighted_attainment += role_weight * effective_ratio

            if is_required:
                required_weight += role_weight
                required_attainment += role_weight * raw_ratio

            if is_verified and current_score > 0:
                verified_weight += role_weight

            detail = {
                "skill_name": s_name,
                "current_score": round(current_score, 1),
                "required_level": round(req_level, 1),
                "importance": importance,
                "is_required": is_required,
                "is_verified": is_verified,
                "gap": round(max(0.0, req_level - current_score), 1),
            }
            if current_score >= req_level * 0.85:
                matched_skills.append(detail)
            else:
                missing_or_weak.append(detail)

        # Cosine similarity between weighted user vector and job vector
        u_norm = float(np.linalg.norm(u_vec))
        j_norm = float(np.linalg.norm(j_vec))
        vec_cosine = float(np.dot(u_vec, j_vec) / (u_norm * j_norm)) if (u_norm > 0 and j_norm > 0) else 0.0

        attainment_score = (weighted_attainment / total_weight) if total_weight > 0 else 0.0
        required_coverage = (required_attainment / required_weight) if required_weight > 0 else 0.0
        verified_confidence = (verified_weight / total_weight) if total_weight > 0 else 0.0

        # Zero-skill guard: prevent semantic/metadata text similarity from leaking a non-zero
        # compatibility score when the user has 0 skill attainment and 0 required coverage.
        if attainment_score == 0.0 and required_coverage == 0.0:
            semantic_sim = 0.0
            hybrid_01 = 0.0
        else:
            # Hybrid score out of 100
            hybrid_01 = (
                0.55 * attainment_score
                + 0.25 * vec_cosine
                + 0.10 * semantic_sim
                + 0.10 * verified_confidence
            )
            # Penalize softly if core required skill coverage is very low
            if required_coverage < 0.4:
                hybrid_01 *= (0.75 + 0.625 * required_coverage)

        match_score = round(min(100.0, max(0.0, hybrid_01 * 100.0)), 2)
        req_cov_pct = round(required_coverage * 100.0, 1)
        ver_conf_pct = round(verified_confidence * 100.0, 1)

        missing_or_weak.sort(key=lambda d: (-(d["gap"] * d["importance"]), 0 if d["is_required"] else 1))
        matched_skills.sort(key=lambda d: (-d["importance"], -d["current_score"]))

        return CareerMatchResult(
            job_title=job["title"],
            category=job["category"],
            match_score=match_score,
            compatibility_tier=_compatibility_tier(match_score, req_cov_pct),
            required_coverage_pct=req_cov_pct,
            verified_confidence_pct=ver_conf_pct,
            matched_skills=matched_skills,
            missing_or_weak_skills=missing_or_weak,
            education_req=job.get("education_req", ""),
            experience_level=job.get("experience_level", ""),
            alternative_roles=job.get("alternative_roles", []),
            disclaimer=(
                "Compatibility reflects alignment with technical skill requirements only. "
                "Employers also evaluate education, project depth, experience, and domain fit."
            ),
            component_scores={
                "weighted_attainment": round(attainment_score * 100.0, 1),
                "skill_vector_cosine": round(vec_cosine * 100.0, 1),
                "semantic_alignment": round(semantic_sim * 100.0, 1),
                "verification_confidence": ver_conf_pct,
            },
        )

    def rank_hybrid(self, user_skill_map: Dict[str, dict]) -> List[CareerMatchResult]:
        """Evaluate and rank all 10 job roles using the Hybrid Recommendation Model."""
        sem_map = self._semantic_pair_map(user_skill_map)
        results = [
            self.evaluate_job_hybrid(user_skill_map, job, semantic_sim=sem_map.get(job["title"], 0.0))
            for job in self.job_profiles
        ]
        results.sort(key=lambda r: (-r.match_score, -r.required_coverage_pct, r.job_title))
        return results
