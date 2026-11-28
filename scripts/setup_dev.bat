@echo off
echo ==============================================================
echo Automated Remote Server Health Monitor - Local Setup (Windows)
echo ==============================================================

if not exist .env (
    echo Copying .env.example to .env...
    copy .env.example .env
)

echo [1/3] Setting up Python virtual environment...
if not exist backend\.venv (
    python -m venv backend\.venv
)

echo [2/3] Installing backend dependencies...
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

echo [3/3] Installing frontend dependencies...
cd frontend
call npm.cmd install
cd ..

echo ==============================================================
echo Setup Complete!
echo Run Backend:  .\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
echo Run Frontend: cd frontend && npm.cmd run dev
echo ==============================================================
pause
