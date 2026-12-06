@echo off
setlocal
set ROOT=%~dp0

echo === Starting SkillPath AI Backend (FastAPI) ===
cd /d "%ROOT%backend"
if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    python -m venv .venv
)
call ".venv\Scripts\activate.bat"
python -c "import fastapi, sklearn, sqlalchemy" 2>nul
if errorlevel 1 (
    echo Installing backend dependencies...
    pip install -r requirements.txt
)
start "SkillPath AI Backend" cmd /k "cd /d "%ROOT%backend" && call .venv\Scripts\activate.bat && uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"

echo === Starting SkillPath AI Frontend (Vite + React) ===
cd /d "%ROOT%frontend"
if not exist "node_modules" (
    echo Installing frontend dependencies...
    call npm install
)
start "SkillPath AI Frontend" cmd /k "cd /d "%ROOT%frontend" && npm run dev"

timeout /t 3 /nobreak >nul
start "" "http://localhost:5173"
echo SkillPath AI is launching at http://localhost:5173 (Backend API at http://localhost:8000/docs).
