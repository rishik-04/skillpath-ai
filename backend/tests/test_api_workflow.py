"""End-to-end API integration test for the 6-step SkillPath AI workflow."""

from __future__ import annotations

import gc
import io
import os
import sys
import zipfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = "sqlite:///./test_skillpath.db"

from fastapi.testclient import TestClient  # noqa: E402
from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402


def test_end_to_end_student_workflow():
    db_file = Path("test_skillpath.db")
    engine.dispose()
    if db_file.exists():
        db_file.unlink(missing_ok=True)

    try:
        with TestClient(app) as client:
            # 1. Register new student -> requires email OTP verification before login
            reg = client.post(
                "/api/auth/register",
                json={
                    "name": "Test Student",
                    "email": "student@example.com",
                    "password": "password123",
                    "education": "B.Tech",
                    "branch": "CSE",
                    "year": "3rd Year",
                },
            )
            assert reg.status_code == 201
            reg_data = reg.json()
            assert reg_data["requires_verification"] is True
            assert reg_data["dev_code"]

            # Login blocked with 403 before verification
            unverified_login = client.post(
                "/api/auth/login",
                json={"email": "student@example.com", "password": "password123"},
            )
            assert unverified_login.status_code == 403

            # Resend verification code & verify email
            resend = client.post("/api/auth/send-verification", json={"email": "student@example.com"})
            assert resend.status_code == 200
            otp = resend.json()["dev_code"]

            bad_verify = client.post(
                "/api/auth/verify-email",
                json={"email": "student@example.com", "code": "000000"},
            )
            assert bad_verify.status_code == 400

            verify = client.post(
                "/api/auth/verify-email",
                json={"email": "student@example.com", "code": otp},
            )
            assert verify.status_code == 200
            assert verify.json()["user"]["is_verified"] is True
            token = verify.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            # Forgot password -> reset password -> login with new password
            forgot = client.post("/api/auth/forgot-password", json={"email": "student@example.com"})
            assert forgot.status_code == 200
            reset_code = forgot.json()["dev_code"]

            reset_res = client.post(
                "/api/auth/reset-password",
                json={"email": "student@example.com", "code": reset_code, "new_password": "newpassword123"},
            )
            assert reset_res.status_code == 200

            new_login = client.post(
                "/api/auth/login",
                json={"email": "student@example.com", "password": "newpassword123"},
            )
            assert new_login.status_code == 200

            # Demo login still bypasses email verification in one click
            demo = client.post("/api/auth/demo")
            assert demo.status_code == 200
            assert demo.json()["access_token"]

            # 2. Fetch skills and jobs
            skills = client.get("/api/skills").json()
            python_skill = next(s for s in skills if s["skill_name"] == "Python")
            ml_skill = next(s for s in skills if s["skill_name"] == "Machine Learning")

            jobs = client.get("/api/jobs").json()
            ds_job = next(j for j in jobs if j["title"] == "Data Scientist")

            # 3. Step 1: Enter self-assessed skills
            save_res = client.post(
                "/api/profile/skills",
                headers=headers,
                json={
                    "skills": [
                        {"skill_id": python_skill["skill_id"], "self_rating": 75, "project_experience": "CLI scripts"},
                        {"skill_id": ml_skill["skill_id"], "self_rating": 25, "project_experience": ""},
                    ]
                },
            )
            assert save_res.status_code == 200
            prof_skills = {s["skill_name"]: s for s in save_res.json()["skills"]}
            assert prof_skills["Python"]["is_verified"] is False
            assert prof_skills["Python"]["final_score"] == 75.0

            # 4. Step 2: Take Python Attempt 1 (20 dynamic questions) and Attempt 2 (20 non-overlapping questions)
            start_res_1 = client.post(
                "/api/assessment/start",
                headers=headers,
                json={"skill_id": python_skill["skill_id"], "difficulty": "Mixed"},
            )
            assert start_res_1.status_code == 200
            quiz1 = start_res_1.json()
            assert quiz1["bank_size"] == 100
            assert len(quiz1["questions"]) == 20
            assert quiz1["attempt_number"] == 1
            assert len(quiz1["topics_covered"]) >= 8
            q1_ids = {q["question_id"] for q in quiz1["questions"]}

            submit_res_1 = client.post(
                "/api/assessment/submit",
                headers=headers,
                json={
                    "assessment_id": quiz1["assessment_id"],
                    "skill_id": python_skill["skill_id"],
                    "difficulty": "Mixed",
                    "answers": [
                        {"question_id": q["question_id"], "selected_answer": q["options"][0]}
                        for q in quiz1["questions"]
                    ],
                },
            )
            assert submit_res_1.status_code == 200
            sub1 = submit_res_1.json()
            assert sub1["self_rating"] == 75.0
            assert sub1["attempt_number"] == 1
            assert sub1["previous_score"] is None
            assert "topic_breakdown" in sub1

            # Retake Attempt 2: verify zero overlap with Attempt 1 and retake analytics fields
            start_res_2 = client.post(
                "/api/assessment/start",
                headers=headers,
                json={"skill_id": python_skill["skill_id"], "difficulty": "Mixed"},
            )
            assert start_res_2.status_code == 200
            quiz2 = start_res_2.json()
            assert len(quiz2["questions"]) == 20
            assert quiz2["attempt_number"] == 2
            assert quiz2["fresh_question_count"] == 20
            q2_ids = {q["question_id"] for q in quiz2["questions"]}
            assert q1_ids.isdisjoint(q2_ids)

            submit_res_2 = client.post(
                "/api/assessment/submit",
                headers=headers,
                json={
                    "assessment_id": quiz2["assessment_id"],
                    "skill_id": python_skill["skill_id"],
                    "difficulty": "Mixed",
                    "answers": [
                        {"question_id": q["question_id"], "selected_answer": q["options"][0]}
                        for q in quiz2["questions"]
                    ],
                },
            )
            assert submit_res_2.status_code == 200
            sub2 = submit_res_2.json()
            assert sub2["attempt_number"] == 2
            assert sub2["previous_score"] == sub1["test_score"]
            assert sub2["improvement_points"] is not None
            assert len(sub2["attempt_series"]) == 2

            analytics_res = client.get(
                f"/api/assessment/analytics?skill_id={python_skill['skill_id']}",
                headers=headers,
            )
            assert analytics_res.status_code == 200
            assert analytics_res.json()["total_attempts"] == 2

            hist_res = client.get("/api/assessment/history", headers=headers)
            assert hist_res.status_code == 200
            hist_items = hist_res.json()
            assert [h["attempt_number"] for h in hist_items] == [2, 1]

            # 5. Steps 3 & 4: Evaluate target career and verify role switch propagation
            eval_res = client.post(
                "/api/career/evaluate",
                headers=headers,
                json={"target_job_id": ds_job["job_id"]},
            )
            assert eval_res.status_code == 200
            eval_data = eval_res.json()
            assert eval_data["target_evaluation"]["job_title"] == "Data Scientist"
            assert len(eval_data["alternative_roles"]) == 9
            assert len(eval_data["skill_gaps"]) > 0

            de_job = next(j for j in jobs if j["title"] == "Data Engineer")
            client.post("/api/career/evaluate", headers=headers, json={"target_job_id": de_job["job_id"]})
            prof_after = client.get("/api/profile", headers=headers).json()
            assert prof_after["target_job_id"] == de_job["job_id"]

            # 6. Steps 5 & 6: Generate roadmap (visual flowchart data) and update progress
            rm_res = client.post(
                "/api/roadmap/generate",
                headers=headers,
                json={"target_job_id": de_job["job_id"]},
            )
            assert rm_res.status_code == 200
            rm_data = rm_res.json()
            assert rm_data["target_job_title"] == "Data Engineer"
            items = rm_data["items"]
            assert len(items) > 0
            assert "starting_verified_skills" in rm_data
            assert "has_assessment" in items[0]
            assert items[0]["gap_level"] in ("Beginner", "Intermediate", "Advanced")

            prog_res = client.patch(
                f"/api/roadmap/stages/{items[0]['item_id']}/status",
                headers=headers,
                json={"status": "in_progress"},
            )
            assert prog_res.status_code == 200
            assert prog_res.json()["status"] == "in_progress"

            # Regenerating roadmap preserves stage order & in_progress status
            regen_res = client.post(
                "/api/roadmap/generate",
                headers=headers,
                json={"target_job_id": de_job["job_id"]},
            )
            assert regen_res.status_code == 200
            regen_items = regen_res.json()["items"]
            assert regen_items[0]["skill_id"] == items[0]["skill_id"]
            assert regen_items[0]["status"] == "in_progress"

            comp_res = client.patch(
                "/api/roadmap/progress",
                headers=headers,
                json={"item_id": regen_items[0]["item_id"], "status": "completed"},
            )
            assert comp_res.status_code == 200
            assert comp_res.json()["reassessment_required"] is True

            # 7. ML Lab endpoints
            ml_eval = client.get("/api/ml/evaluation")
            assert ml_eval.status_code == 200
            assert len(ml_eval.json()["career_matching_comparison"]) == 3

            # 8. Feature 1: Resume Parser & Auto-Skill Seeding (protects verified Python score)
            body_xml = (
                "<w:p><w:r><w:t>Technical Skills</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>Python, Docker</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>Projects</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>Built containerized ETL pipeline with Docker and Python.</w:t></w:r></w:p>"
            )
            doc_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                f"<w:body>{body_xml}</w:body></w:document>"
            )
            docx_buf = io.BytesIO()
            with zipfile.ZipFile(docx_buf, "w") as zf:
                zf.writestr("word/document.xml", doc_xml)

            parse_res = client.post(
                "/api/skills/parse-resume",
                headers=headers,
                files={
                    "file": (
                        "student_resume.docx",
                        docx_buf.getvalue(),
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )
            assert parse_res.status_code == 200
            parsed = parse_res.json()
            assert parsed["detected_count"] >= 2
            parsed_by_name = {s["skill_name"]: s for s in parsed["suggestions"]}
            assert parsed_by_name["Python"]["is_verified"] is True
            assert parsed_by_name["Python"]["preserve_verified"] is True
            assert parsed_by_name["Docker"]["suggested_rating"] == 75.0

            docker_skill = next(s for s in skills if s["skill_name"] == "Docker")
            seed_res = client.post(
                "/api/profile/skills",
                headers=headers,
                json={
                    "skills": [
                        {
                            "skill_id": docker_skill["skill_id"],
                            "self_rating": 75,
                            "project_experience": "[Project] Built containerized ETL pipeline with Docker.",
                            "source": "resume",
                        }
                    ]
                },
            )
            assert seed_res.status_code == 200
            seeded_map = {s["skill_name"]: s for s in seed_res.json()["skills"]}
            assert seeded_map["Docker"]["source"] == "resume"

            # Undo Resume Seed: clears Docker (resume) while leaving ML (manual) and Python (verified) untouched
            undo_res = client.delete("/api/skills/resume-seed", headers=headers)
            assert undo_res.status_code == 200
            assert undo_res.json()["reset_count"] == 1
            after_undo = {s["skill_name"]: s for s in undo_res.json()["skills"]}
            assert after_undo["Docker"]["self_rating"] == 0.0
            assert after_undo["Docker"]["project_experience"] == ""
            assert after_undo["Machine Learning"]["self_rating"] == 25.0
            assert after_undo["Python"]["is_verified"] is True

            # Reset Unverified: clears unverified Machine Learning (manual) while preserving verified Python
            reset_unv_res = client.delete("/api/skills/reset-unverified", headers=headers)
            assert reset_unv_res.status_code == 200
            assert reset_unv_res.json()["reset_count"] >= 1
            after_reset = {s["skill_name"]: s for s in reset_unv_res.json()["skills"]}
            assert after_reset["Machine Learning"]["self_rating"] == 0.0
            assert after_reset["Python"]["is_verified"] is True
            assert after_reset["Python"]["verified_score"] is not None

            # Confirm roadmap stage deliverables checklist is included cleanly
            latest_rm = client.get("/api/roadmap", headers=headers)
            assert latest_rm.status_code == 200
            first_stage = latest_rm.json()["items"][0]
            assert len(first_stage["deliverables"]) == 3
    finally:
        gc.collect()
        engine.dispose()
        if db_file.exists():
            db_file.unlink(missing_ok=True)
