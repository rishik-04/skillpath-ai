"""Pydantic request and response schemas for SkillPath AI."""

from __future__ import annotations

from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=6, max_length=120)
    education: str = ""
    branch: str = ""
    year: str = ""
    interests: str = ""
    experience_years: float = 0.0


class LoginRequest(BaseModel):
    email: str
    password: str


class SendVerificationRequest(BaseModel):
    email: str


class VerifyEmailRequest(BaseModel):
    email: str
    code: str


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    email: str
    code: str
    new_password: str = Field(..., min_length=6, max_length=120)


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    education: Optional[str] = None
    branch: Optional[str] = None
    year: Optional[str] = None
    interests: Optional[str] = None
    experience_years: Optional[float] = None
    target_job_id: Optional[int] = None


class SkillInputItem(BaseModel):
    skill_id: int
    self_rating: float = Field(..., ge=0, le=100)
    project_experience: str = ""
    source: Optional[str] = Field(default=None, pattern="^(manual|resume|test)$")


class UpdateSkillsRequest(BaseModel):
    skills: List[SkillInputItem]


class AssessmentStartRequest(BaseModel):
    skill_id: int
    difficulty: str = "Mixed"  # Beginner, Intermediate, Advanced, or Mixed


class AssessmentAnswerItem(BaseModel):
    question_id: int
    selected_answer: str


class AssessmentSubmitRequest(BaseModel):
    assessment_id: int
    skill_id: int
    difficulty: str = "Mixed"
    answers: List[AssessmentAnswerItem]


class CareerEvaluateRequest(BaseModel):
    target_job_id: Optional[int] = None


class RoadmapGenerateRequest(BaseModel):
    target_job_id: Optional[int] = None


class RoadmapProgressRequest(BaseModel):
    item_id: int
    status: str = Field(..., pattern="^(not_started|in_progress|completed)$")


class RoadmapStageStatusRequest(BaseModel):
    status: str = Field(..., pattern="^(not_started|in_progress|completed)$")


class ExtractJDRequest(BaseModel):
    description: str = Field(..., min_length=10)
