#!/usr/bin/env bash
set -e

echo "=============================================================="
echo "Automated Remote Server Health Monitor - Local Setup (Linux)"
echo "=============================================================="

if [ ! -f .env ]; then
    echo "Copying .env.example to .env..."
    cp .env.example .env
fi

echo "[1/3] Setting up Python virtual environment..."
if [ ! -d "backend/.venv" ]; then
    python3 -m venv backend/.venv
fi

echo "[2/3] Installing backend dependencies..."
source backend/.venv/bin/activate
pip install -r backend/requirements.txt

echo "[3/3] Installing frontend dependencies..."
cd frontend
npm install
cd ..

echo "=============================================================="
echo "Setup Complete!"
echo "Run Backend:  cd backend && uvicorn app.main:app --reload --port 8000"
echo "Run Frontend: cd frontend && npm run dev"
echo "=============================================================="
