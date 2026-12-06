"""Authentication routes: register, email OTP verification, login, forgot/reset password, and demo bypass."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SendVerificationRequest,
    VerifyEmailRequest,
)
from app.security import create_access_token, hash_password, verify_password
from app.services.mailer import send_otp_email

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _generate_otp() -> str:
    return str(secrets.randbelow(900000) + 100000)


def _user_summary(user: User) -> dict:
    return {
        "user_id": user.user_id,
        "name": user.name,
        "email": user.email,
        "education": user.education,
        "branch": user.branch,
        "year": user.year,
        "interests": user.interests,
        "experience_years": user.experience_years,
        "target_job_id": user.target_job_id,
        "profile_version": user.profile_version,
        "is_verified": user.is_verified,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    clean_email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == clean_email).first()
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists")

    code = _generate_otp()
    user = User(
        name=payload.name.strip(),
        email=clean_email,
        password_hash=hash_password(payload.password),
        education=payload.education,
        branch=payload.branch,
        year=payload.year,
        interests=payload.interests,
        experience_years=payload.experience_years,
        profile_version=1,
        is_verified=False,
        verification_code=code,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    _sent, dev_mode = send_otp_email(
        clean_email,
        "SkillPath AI — Verify Your Email",
        f"Your SkillPath AI 6-digit verification code is: {code}",
    )

    return {
        "message": "Account created. Please verify your email with the 6-digit code.",
        "email": clean_email,
        "requires_verification": True,
        "dev_mode": dev_mode,
        "dev_code": code if dev_mode else None,
    }


@router.post("/send-verification")
def send_verification(payload: SendVerificationRequest, db: Session = Depends(get_db)):
    clean_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == clean_email).first()
    if user is None:
        raise HTTPException(status_code=404, detail="No account found with this email")

    if user.is_verified:
        return {
            "message": "This email is already verified. You can sign in directly.",
            "email": clean_email,
            "already_verified": True,
            "dev_mode": False,
            "dev_code": None,
        }

    code = _generate_otp()
    user.verification_code = code
    db.commit()

    _sent, dev_mode = send_otp_email(
        clean_email,
        "SkillPath AI — Your Email Verification Code",
        f"Your SkillPath AI 6-digit verification code is: {code}",
    )

    return {
        "message": "Verification code sent to your email.",
        "email": clean_email,
        "already_verified": False,
        "dev_mode": dev_mode,
        "dev_code": code if dev_mode else None,
    }


@router.post("/verify-email")
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    clean_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == clean_email).first()
    if user is None:
        raise HTTPException(status_code=404, detail="No account found with this email")

    if not user.verification_code or user.verification_code.strip() != payload.code.strip():
        raise HTTPException(status_code=400, detail="Invalid verification code")

    user.is_verified = True
    user.verification_code = None
    db.commit()
    db.refresh(user)

    token = create_access_token(user.user_id, user.email)
    return {"access_token": token, "token_type": "bearer", "user": _user_summary(user)}


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    clean_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == clean_email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if not user.is_verified:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Email not verified")

    token = create_access_token(user.user_id, user.email)
    return {"access_token": token, "token_type": "bearer", "user": _user_summary(user)}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    clean_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == clean_email).first()
    if user is None:
        raise HTTPException(status_code=404, detail="No account found with this email")

    code = _generate_otp()
    user.reset_token = code
    user.reset_token_expires = datetime.now(timezone.utc) + timedelta(minutes=15)
    db.commit()

    _sent, dev_mode = send_otp_email(
        clean_email,
        "SkillPath AI — Password Reset Code",
        f"Your SkillPath AI 6-digit password reset code (valid for 15 minutes) is: {code}",
    )

    return {
        "message": "A 6-digit password reset code has been sent (valid for 15 minutes).",
        "email": clean_email,
        "expires_in_minutes": 15,
        "dev_mode": dev_mode,
        "dev_code": code if dev_mode else None,
    }


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    clean_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == clean_email).first()
    if user is None:
        raise HTTPException(status_code=404, detail="No account found with this email")

    if not user.reset_token or user.reset_token.strip() != payload.code.strip():
        raise HTTPException(status_code=400, detail="Invalid password reset code")

    if user.reset_token_expires is None:
        raise HTTPException(status_code=400, detail="Password reset code has expired")

    expires_at = user.reset_token_expires
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Password reset code has expired")

    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires = None
    user.is_verified = True
    db.commit()

    return {"message": "Password reset successfully. You can now sign in with your new password."}


@router.post("/demo")
def demo_login(db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == "demo@skillpath.ai").first()
    if user is None:
        raise HTTPException(status_code=404, detail="Demo user not seeded")
    if not user.is_verified:
        user.is_verified = True
        db.commit()
    token = create_access_token(user.user_id, user.email)
    return {"access_token": token, "token_type": "bearer", "user": _user_summary(user)}
