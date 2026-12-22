"""FastAPI application entry point for SkillPath AI."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.config import CORS_ORIGINS
from app.database import Base, SessionLocal, engine
from app.models import AssessmentResult
from app.routers import assessment, auth, career, ml_lab, profile, resume, roadmap
from app.seed import seed_database


def _ensure_schema_columns() -> None:
    """Safely add newly introduced columns when upgrading an existing local database."""
    insp = inspect(engine)
    migrations = {
        "users": [
            ("is_verified", "BOOLEAN NOT NULL DEFAULT 1"),
            ("verification_code", "VARCHAR(16)"),
            ("reset_token", "VARCHAR(16)"),
            ("reset_token_expires", "TIMESTAMP"),
        ],
        "user_skills": [
            ("source", "VARCHAR(30) NOT NULL DEFAULT 'manual'"),
        ],
        "assessments": [
            ("questions_per_attempt", "INTEGER NOT NULL DEFAULT 15"),
        ],
        "questions": [
            ("topic", "VARCHAR(120) NOT NULL DEFAULT 'Core Fundamentals'"),
        ],
        "assessment_results": [
            ("attempt_number", "INTEGER NOT NULL DEFAULT 1"),
            ("question_ids_json", "TEXT DEFAULT '[]'"),
            ("topic_breakdown_json", "TEXT DEFAULT '{}'"),
        ],
    }
    with engine.begin() as conn:
        existing_tables = set(insp.get_table_names())
        for table, cols in migrations.items():
            if table not in existing_tables:
                continue
            existing_cols = {c["name"] for c in insp.get_columns(table)}
            for col_name, col_def in cols:
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}"))


def _backfill_attempt_numbers(db) -> None:
    """Ensure existing AssessmentResult rows have sequential per-(user, skill) attempt numbers."""
    rows = (
        db.query(AssessmentResult)
        .order_by(AssessmentResult.user_id.asc(), AssessmentResult.skill_id.asc(), AssessmentResult.taken_at.asc(), AssessmentResult.result_id.asc())
        .all()
    )
    counters = {}
    changed = False
    for r in rows:
        key = (r.user_id, r.skill_id)
        counters[key] = counters.get(key, 0) + 1
        if r.attempt_number != counters[key]:
            r.attempt_number = counters[key]
            changed = True
    if changed:
        db.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_schema_columns()
    db = SessionLocal()
    try:
        seed_database(db)
        _backfill_attempt_numbers(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="SkillPath AI API",
    description="Intelligent Skill Gap Analysis and Personalized Career Roadmap Recommendation System",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(resume.router)
app.include_router(assessment.router)
app.include_router(career.router)
app.include_router(roadmap.router)
app.include_router(ml_lab.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "SkillPath AI"}
