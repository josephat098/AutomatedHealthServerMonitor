# User Manual & Getting Started Guide

## Quick Start (Local Development)

### 1. Prerequisites
- Python 3.11+
- Node.js 18+ and npm
- Git

### 2. Backend Initialization
```bash
# In the repository root:
cd backend
python -m venv .venv

# On Windows:
.\.venv\Scripts\activate
# On Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
API Documentation will be live at: `http://localhost:8000/docs`

### 3. Frontend Initialization
```bash
# In a new terminal:
cd frontend
npm install
npm run dev
```
Web Dashboard will be live at: `http://localhost:5173`

### 4. Default Super Administrator Credentials
- **Username**: `superadmin`
- **Password**: `AdminSecurePassword123!`
- **Email**: `admin@servermonitor.local`

*Always update default credentials after first production deployment!*
