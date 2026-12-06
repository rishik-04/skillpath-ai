"""ML Lab routes: live NLP job description extractor & Model A/B/C evaluation metrics."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas import ExtractJDRequest
from app.services.ml_registry import (
    get_evaluation_benchmark,
    get_jd_extractor,
    get_job_descriptions_corpus,
    get_jobs_catalog,
    get_skills_catalog,
)
from ml.evaluation import run_model_comparison_experiment

router = APIRouter(prefix="/api/ml", tags=["ml-lab"])


@router.post("/extract-jd")
def extract_jd_skills(payload: ExtractJDRequest):
    extractor = get_jd_extractor()
    return extractor.extract_summary(payload.description)


@router.get("/job-descriptions")
def list_sample_job_descriptions():
    return get_job_descriptions_corpus()


@router.get("/evaluation")
def get_ml_evaluation():
    return run_model_comparison_experiment(
        skills_catalog=get_skills_catalog(),
        job_profiles=get_jobs_catalog(),
        benchmark_profiles=get_evaluation_benchmark(),
        job_descriptions=get_job_descriptions_corpus(),
        k=3,
    )
