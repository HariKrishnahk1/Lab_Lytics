# LABLYTICS Architecture Overview

```
React + Vite + TypeScript + Tailwind (User & Admin Portals)
            │ HTTPS / JWT Bearer
            ▼
FastAPI (/api/v1) ──► SlowAPI Rate Limit + RBAC + Audit Logger
   ├── Upload Validator (ext + MIME + magic bytes + malware hook + Fernet encryption)
   ├── OCR Pipeline (PyMuPDF text layer + pdfplumber tables -> OpenCV + Tesseract fallback)
   ├── Parser Registry (YAML synonym configs: CBC -> KFT -> LFT -> Lipid -> Generic fallback)
   ├── Verification Workflow (raw OCR preserved encrypted; confirmed rows unlock trends)
   ├── Trends & Range Engine (strictly report-printed ranges, UNIT_MISMATCH, null gaps)
   └── ML Module (scikit-learn IsolationForest per user/test, min 5 samples)
            │
   PostgreSQL (prod) / SQLite (local dev/tests)  +  Redis/Celery worker  +  Encrypted Disk Storage
```

## Key Design Constraints
- **Safety boundary:** Non-diagnostic wording enforced centrally via `app/core/safety.py` and mirrored in frontend constants and unit tests.
- **Data encryption:** Files on disk use Fernet symmetric encryption with randomized UUID filenames stored outside the web root. Extracted values (`value_numeric_enc`, `value_text_enc`), raw OCR (`raw_ocr_enc`), filenames, lab names, and user full names are encrypted at rest.
- **Reference ranges:** No global default reference ranges exist anywhere in the codebase. Every result carries its own printed `reference_low`, `reference_high`, and `reference_text`.
- **Missing data:** Absent tests or unreadable values remain `null` / `MISSING`. Trend charts use `connectNulls={false}` so gaps stay visually broken.
- **Admin privacy:** Admin upload queue and dashboard expose metadata and aggregates only. Inspecting a specific user report requires `POST /api/v1/admin/uploads/{id}/inspect` with a mandatory written reason recorded in `audit_logs`.
