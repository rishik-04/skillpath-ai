# SkillPath AI — Intelligent Skill Gap Analysis & Personalized Career Roadmap System

**Know Your Skills. Discover Your Opportunities. Build Your Career.**

SkillPath AI evaluates what a student currently knows (combining self-assessment with objective technical skill assessments), analyzes career readiness across 10 industry job roles, identifies prioritized skill gaps, and builds a prerequisite-ordered personalized learning roadmap that updates dynamically as the student reassesses their skills.

---

## Key Capabilities

1. **6-Step Dynamic Workflow**
   - **Profile & Onboarding**: Education, branch, year, interests, and experience (demographic fields are excluded from ML ranking).
   - **Step 1 — Self-Assessment**: 0–100 standardized scale (`0 Not learned`, `25 Beginner`, `50 Intermediate`, `75 Advanced`, `100 Expert`). Unassessed skills remain marked **Unverified** rather than zeroed out.
   - **Step 2 — Technical Skill Assessments**: MCQ and code-snippet tests combining via:
     $$S_{\text{final}} = 0.30\,S_{\text{self}} + 0.70\,S_{\text{test}}$$
   - **Step 3 — Target Job Selection**: 10 curated roles (`Data Analyst`, `Data Scientist`, `Data Engineer`, `ML Engineer`, `AI Engineer`, `Business Analyst`, `BI Analyst`, `Python Developer`, `Java Developer`, `Cloud Engineer`).
   - **Step 4 — ML Career Evaluation & Eligibility**: Explainable Hybrid Recommender + alternative career eligibility ranking + prioritized skill gaps (`Gap = max(0, Required - Current)`, `Priority = Gap × Importance`).
   - **Step 5 — Personalized Learning Roadmap**: Prerequisite-ordered topological sequence using curated external learning resources and milestone projects.
   - **Step 6 — Reassessment Cycle**: Completing learning modules records progress, while verified proficiency rises only upon passing a reassessment, creating a versioned history across `profile_version`s.

2. **ML Pipeline & Evaluation Suite (`backend/ml/`)**
   - `nlp_extractor.py`: Job Description NLP skill extractor (alias normalization, TF-IDF scoring, required vs. preferred cue classification, optional spaCy lemmatization).
   - `matching_engine.py`: Compares **Model A (TF-IDF + Cosine)**, **Model B (Semantic Embeddings)**, and **Model C (Hybrid Explainable Recommender)**.
   - `gap_engine.py`: Weighted proficiency combination & gap prioritization.
   - `roadmap_engine.py`: Prerequisite-aware topological roadmap sequencer.
   - `evaluation.py`: Computes `Precision@K`, `Recall@K`, `NDCG@K` on held-out expert-reviewed profiles and `Precision / Recall / F1` on held-out test job descriptions.

---

## Project Structure

```text
skillpath-ai/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entry point & lifespan DB seeding
│   │   ├── config.py            # SQLite default or PostgreSQL DATABASE_URL
│   │   ├── database.py          # SQLAlchemy session & engine
│   │   ├── models.py            # 13 relational tables (users, user_skills, jobs, ...)
│   │   ├── schemas.py           # Pydantic request schemas
│   │   ├── security.py          # PBKDF2 password hashing & HMAC bearer tokens
│   │   ├── seed.py              # Idempotent dataset + demo student seeder
│   │   ├── services/            # Dataset & ML engine registry
│   │   └── routers/             # auth, profile, assessment, career, roadmap, ml_lab
│   ├── data/                    # Curated skills, jobs, questions, resources, JDs, benchmark
│   ├── ml/                      # 5 ML components + evaluation benchmark
│   ├── tests/                   # Pytest unit & end-to-end API workflow tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api.js
│   │   ├── App.jsx
│   │   └── components/          # AuthView, ProfileView, SkillsView, AssessmentView, CareerDashboardView, RoadmapView, MLLabView
│   ├── package.json
│   └── vite.config.js
└── docker-compose.yml           # Optional PostgreSQL + Backend + Frontend stack
```

---

## Quick Start (Local Development)

### 1. Backend (FastAPI + SQLite by default)
```bash
cd backend
python -m venv .venv
# On Windows PowerShell:
.venv\Scripts\Activate.ps1
# On macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
- API Docs (Swagger): `http://localhost:8000/docs`
- Demo Student Account: click **"Explore with Demo Student (Aarav Sharma)"** on the login page (`demo@skillpath.ai` / `demo1234`).

### 2. Frontend (React + Vite + Tailwind + Recharts)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Vite proxies `/api/*` directly to `http://localhost:8000`.

### 3. Run Automated Tests
```bash
cd backend
pytest -v
```

### 4. Optional: Run Full Stack with PostgreSQL via Docker
```bash
docker compose up --build
```
