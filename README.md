# LABLYTICS — Lab Report Understanding & Tracking Platform

> **CRITICAL SAFETY DISCLAIMER:**
> LABLYTICS only helps you read and track values printed on your lab report. It does not diagnose conditions or recommend treatment. Please consult a qualified doctor for interpretation.

LABLYTICS is a full-stack web application that lets users upload laboratory reports (PDF, PNG, JPG/JPEG), extract test values via PDF text extraction or OCR, **manually verify every row side by side**, store files & values encrypted at rest, and track values over time using **only the reference ranges printed on each report**, with non-diagnostic statistical outlier flags (`IsolationForest`).

## Monorepo Structure
```
/backend    FastAPI, SQLAlchemy 2.x, Alembic, OCR pipeline, YAML synonym parsers, IsolationForest, pytest
/frontend   React 18 + Vite + TypeScript + Tailwind CSS + Recharts + RHF/Zod + Vitest + Playwright
/ml         Model card & standalone synthetic cohort training script
/scripts    Synthetic lab report generator & pre-commit upload guard
/tests/fixtures/synthetic   Generated watermarked PDF & image fixtures (clean, blurred, rotated, noisy, locked)
/docs       Architecture, Privacy, API, Model Card, Accessibility & Security Checklist
docker-compose.yml          PostgreSQL + Redis + FastAPI backend + Celery worker + Nginx frontend
```

## Prerequisites & Tesseract OCR Installation

### Windows
1. Install Python 3.11+ (`py --version`) and Node.js 20+ (`node --version`).
2. Install Tesseract OCR from UB Mannheim installer:
   - Winget: `winget install UB-Mannheim.TesseractOCR`
   - Default path: `C:\Program Files\Tesseract-OCR\tesseract.exe`
   - Either add it to `PATH` or set `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe` in `.env`.

### macOS
```bash
brew install python node tesseract postgresql@16 redis
```

### Linux (Ubuntu / Debian)
```bash
sudo apt-get update
sudo apt-get install -y python3-venv python3-pip nodejs npm tesseract-ocr tesseract-ocr-eng libgl1 libglib2.0-0
```

> **Note:** Digital PDFs with embedded text layers work without Tesseract. If Tesseract is not installed, scanned PDFs and image uploads still complete safely and direct the user to manual entry on the verification screen with a clear warning.

## Quick Start (Docker Compose — Recommended for Full Stack)
```bash
cp .env.example .env
# Edit .env to set strong JWT_SECRET_KEY, ENCRYPTION_KEY (Fernet), POSTGRES_PASSWORD, and SEED_* credentials:
# python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

docker compose up --build
```
- User & Admin UI: `http://localhost:5173`
- Backend API Docs: `http://localhost:8000/api/v1/docs`
- HTTPS note: Place a TLS-terminating reverse proxy (Caddy/Nginx/Traefik) in front in production.

## Local Development (Without Docker)

### 1. Generate synthetic fixtures & demo ML artifact
```bash
# Backend setup
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# Generate synthetic reports (watermarked "SYNTHETIC - NOT A REAL REPORT")
python ../scripts/generate_synthetic_reports.py

# Train synthetic cohort demo model
python ../ml/train_cohort_model.py
```

### 2. Configure environment & start FastAPI backend
```bash
cp ../.env.example ../.env
# For local SQLite without PostgreSQL, set in .env:
#   DATABASE_URL=sqlite:///./lablytics_dev.db
#   USE_CELERY=false
#   ENCRYPTION_KEY=<generated Fernet key>
#   SEED_ADMIN_EMAIL=admin@lablytics.org
#   SEED_ADMIN_PASSWORD=<strong password>
#   SEED_USER_EMAIL=demo@lablytics.org
#   SEED_USER_PASSWORD=<strong password>

uvicorn app.main:app --reload --port 8000
```

### 3. Start React frontend
```bash
cd ../frontend
npm install
npm run dev
```
Open `http://localhost:5173` (Vite proxies `/api` and `/health` to `http://127.0.0.1:8000`).

## Running Tests
```bash
# Backend (pytest: validators, parsers, units, ranges, ML, auth/RBAC, upload->verify->trend flow)
cd backend
pytest

# Frontend unit tests (Vitest + React Testing Library)
cd frontend
npm test

# Frontend production type-check & build
npm run build

# End-to-end tests (with backend + frontend running)
cd frontend
npx playwright install chromium
SEED_ADMIN_EMAIL=admin@lablytics.org SEED_ADMIN_PASSWORD=<pw> npm run test:e2e
```

## Pre-commit Guard (No Real Uploads)
```bash
pip install pre-commit
pre-commit install
```
`scripts/check_no_real_uploads.py` blocks committing any file inside `uploads/` or any PDF/image outside `tests/fixtures/synthetic/`.

## Key Constraints & Trade-Offs
1. **No global default reference ranges:** If a lab omits a reference range, LABLYTICS stores `null` and shows `"Reference range not provided on this report"` with no in/out badge. Trade-off: users won't get inferred flags, ensuring we never impose wrong ranges for a lab's assay.
2. **Mandatory manual verification:** OCR drafts are excluded from trend charts and exports until explicitly confirmed. Trade-off: one extra click per report, eliminating silent OCR errors.
3. **Encrypted extracted values at rest:** Numeric lab values are Fernet-encrypted in `report_results.value_numeric_enc`. Trade-off: trends decrypt a single user's confirmed rows in Python rather than running SQL `AVG()` directly — fast for individual histories while protecting sensitive data at rest.
4. **Statistical-only ML (`IsolationForest`):** Requires >= 5 confirmed values per user/test and labels outliers strictly relative to that user's own history. **Demonstration only** — requires clinical validation before real-world use.
5. **No external paid APIs:** Everything runs locally with PyMuPDF, pdfplumber, OpenCV, Tesseract, and scikit-learn.
6. **Email TLD note:** Pydantic `EmailStr` (`email-validator`) rejects reserved `.local` addresses, so seed examples use `@lablytics.org`.
