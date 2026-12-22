"""SQLAlchemy ORM models matching Section 7 database specification."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(200), unique=True, index=True, nullable=False)
    password_hash = Column(String(256), nullable=False)
    education = Column(String(150), default="")
    branch = Column(String(120), default="")
    year = Column(String(50), default="")
    interests = Column(Text, default="")
    experience_years = Column(Float, default=0.0)
    target_job_id = Column(Integer, ForeignKey("jobs.job_id"), nullable=True)
    profile_version = Column(Integer, default=1, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    verification_code = Column(String(16), nullable=True)
    reset_token = Column(String(16), nullable=True)
    reset_token_expires = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)

    skills = relationship("UserSkill", back_populates="user", cascade="all, delete-orphan")
    target_job = relationship("Job", foreign_keys=[target_job_id])


class Skill(Base):
    __tablename__ = "skills"

    skill_id = Column(Integer, primary_key=True, index=True)
    skill_name = Column(String(120), unique=True, index=True, nullable=False)
    category = Column(String(80), nullable=False)
    aliases_json = Column(Text, default="[]")
    prerequisites_json = Column(Text, default="[]")


class UserSkill(Base):
    __tablename__ = "user_skills"
    __table_args__ = (UniqueConstraint("user_id", "skill_id", name="uq_user_skill"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id = Column(Integer, ForeignKey("skills.skill_id", ondelete="CASCADE"), nullable=False, index=True)
    # Never overwrite self_rating with verified_score or vice-versa
    self_rating = Column(Float, default=0.0, nullable=False)
    verified_score = Column(Float, nullable=True)
    final_score = Column(Float, default=0.0, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    project_experience = Column(Text, default="")
    source = Column(String(30), default="manual", nullable=False)  # manual, resume, test
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    user = relationship("User", back_populates="skills")
    skill = relationship("Skill")


class Job(Base):
    __tablename__ = "jobs"

    job_id = Column(Integer, primary_key=True, index=True)
    title = Column(String(120), unique=True, index=True, nullable=False)
    category = Column(String(80), nullable=False)
    description = Column(Text, nullable=False)
    education_req = Column(Text, default="")
    experience_level = Column(String(120), default="")
    alternative_roles_json = Column(Text, default="[]")

    job_skills = relationship("JobSkill", back_populates="job", cascade="all, delete-orphan")


class JobSkill(Base):
    __tablename__ = "job_skills"
    __table_args__ = (UniqueConstraint("job_id", "skill_id", name="uq_job_skill"),)

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.job_id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id = Column(Integer, ForeignKey("skills.skill_id", ondelete="CASCADE"), nullable=False, index=True)
    importance = Column(Float, default=0.8, nullable=False)
    required_level = Column(Float, default=70.0, nullable=False)
    is_required = Column(Boolean, default=True, nullable=False)

    job = relationship("Job", back_populates="job_skills")
    skill = relationship("Skill")


class Assessment(Base):
    __tablename__ = "assessments"

    assessment_id = Column(Integer, primary_key=True, index=True)
    skill_id = Column(Integer, ForeignKey("skills.skill_id", ondelete="CASCADE"), nullable=False, index=True)
    difficulty = Column(String(40), default="Mixed", nullable=False)
    title = Column(String(160), nullable=False)
    time_limit_minutes = Column(Integer, default=20, nullable=False)
    questions_per_attempt = Column(Integer, default=15, nullable=False)

    skill = relationship("Skill")
    questions = relationship("Question", back_populates="assessment", cascade="all, delete-orphan")


class Question(Base):
    __tablename__ = "questions"

    question_id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("assessments.assessment_id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id = Column(Integer, ForeignKey("skills.skill_id", ondelete="CASCADE"), nullable=False, index=True)
    topic = Column(String(120), default="Core Fundamentals", nullable=False)
    difficulty = Column(String(40), nullable=False)
    question_type = Column(String(30), default="mcq", nullable=False)
    question_text = Column(Text, nullable=False)
    code_snippet = Column(Text, nullable=True)
    options_json = Column(Text, nullable=False)
    correct_answer = Column(Text, nullable=False)
    explanation = Column(Text, default="")

    assessment = relationship("Assessment", back_populates="questions")
    skill = relationship("Skill")


class AssessmentResult(Base):
    __tablename__ = "assessment_results"

    result_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    assessment_id = Column(Integer, ForeignKey("assessments.assessment_id", ondelete="CASCADE"), nullable=False)
    skill_id = Column(Integer, ForeignKey("skills.skill_id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number = Column(Integer, default=1, nullable=False)
    difficulty = Column(String(40), default="Mixed")
    score = Column(Float, nullable=False)
    total_questions = Column(Integer, nullable=False)
    correct_count = Column(Integer, nullable=False)
    question_ids_json = Column(Text, default="[]")
    topic_breakdown_json = Column(Text, default="{}")
    details_json = Column(Text, default="[]")
    taken_at = Column(DateTime(timezone=True), default=_utcnow)

    skill = relationship("Skill")


class CareerMatch(Base):
    __tablename__ = "career_matches"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(Integer, ForeignKey("jobs.job_id", ondelete="CASCADE"), nullable=False, index=True)
    profile_version = Column(Integer, nullable=False)
    match_score = Column(Float, nullable=False)
    compatibility_tier = Column(String(60), nullable=False)
    explanation_json = Column(Text, default="{}")
    evaluated_at = Column(DateTime(timezone=True), default=_utcnow)

    job = relationship("Job")


class SkillGap(Base):
    __tablename__ = "skill_gaps"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(Integer, ForeignKey("jobs.job_id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id = Column(Integer, ForeignKey("skills.skill_id", ondelete="CASCADE"), nullable=False, index=True)
    profile_version = Column(Integer, nullable=False)
    current_score = Column(Float, nullable=False)
    required_score = Column(Float, nullable=False)
    gap_score = Column(Float, nullable=False)
    priority_score = Column(Float, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    evaluated_at = Column(DateTime(timezone=True), default=_utcnow)

    skill = relationship("Skill")


class Roadmap(Base):
    __tablename__ = "roadmaps"

    roadmap_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    target_job_id = Column(Integer, ForeignKey("jobs.job_id", ondelete="CASCADE"), nullable=False)
    profile_version = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow)

    target_job = relationship("Job")
    items = relationship("RoadmapItem", back_populates="roadmap", cascade="all, delete-orphan", order_by="RoadmapItem.stage_order")


class RoadmapItem(Base):
    __tablename__ = "roadmap_items"

    item_id = Column(Integer, primary_key=True, index=True)
    roadmap_id = Column(Integer, ForeignKey("roadmaps.roadmap_id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id = Column(Integer, ForeignKey("skills.skill_id", ondelete="CASCADE"), nullable=False)
    stage_order = Column(Integer, nullable=False)
    priority = Column(Float, nullable=False)
    gap_score = Column(Float, default=0.0, nullable=False)
    status = Column(String(40), default="not_started", nullable=False)  # not_started, in_progress, completed
    action_summary = Column(Text, default="")
    milestone_project = Column(Text, default="")
    reassessment_required = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    roadmap = relationship("Roadmap", back_populates="items")
    skill = relationship("Skill")


class LearningResource(Base):
    __tablename__ = "learning_resources"

    resource_id = Column(Integer, primary_key=True, index=True)
    skill_id = Column(Integer, ForeignKey("skills.skill_id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    provider = Column(String(120), default="")
    resource_type = Column(String(60), default="Course")
    difficulty = Column(String(40), default="Beginner")
    url = Column(String(400), nullable=False)
    estimated_hours = Column(Integer, default=5)

    skill = relationship("Skill")
