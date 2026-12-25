# LABLYTICS API Reference (`/api/v1`)

Interactive OpenAPI docs are served automatically by FastAPI:
- Swagger UI: `http://localhost:8000/api/v1/docs`
- ReDoc: `http://localhost:8000/api/v1/redoc`
- OpenAPI JSON: `http://localhost:8000/api/v1/openapi.json`

Every analysis/results endpoint includes a top-level `disclaimer` field containing:
> LABLYTICS only helps you read and track values printed on your lab report. It does not diagnose conditions or recommend treatment. Please consult a qualified doctor for interpretation.

## Endpoint Summary
| Group | Method | Path | Access |
|---|---|---|---|
| System | GET | `/health` | Public |
| Auth | POST | `/api/v1/auth/register` | Public |
| Auth | POST | `/api/v1/auth/login` | Public (lockout after 5 failures) |
| Auth | POST | `/api/v1/auth/refresh` | Refresh token (rotating) |
| Auth | POST | `/api/v1/auth/logout` | Authenticated |
| Auth | GET / PUT | `/api/v1/auth/me` | Authenticated |
| Auth | POST | `/api/v1/auth/change-password` | Authenticated |
| Reports | POST | `/api/v1/reports` | Authenticated (multipart upload) |
| Reports | GET | `/api/v1/reports` | Authenticated (own reports only) |
| Reports | GET | `/api/v1/reports/export?format=csv\|pdf` | Authenticated (own confirmed only) |
| Reports | GET | `/api/v1/reports/{id}` | Owner only |
| Reports | GET | `/api/v1/reports/{id}/preview?page=1` | Owner only |
| Reports | DELETE | `/api/v1/reports/{id}` | Owner only (cascades to file) |
| Extraction | GET | `/api/v1/reports/{id}/extraction` | Owner only |
| Extraction | PUT | `/api/v1/reports/{id}/extraction/verify` | Owner only |
| Results | GET | `/api/v1/results/dashboard` | Authenticated |
| Results | GET | `/api/v1/results/catalog` | Authenticated |
| Results | GET | `/api/v1/results/trends?test={canonical_name}` | Authenticated |
| Admin | GET | `/api/v1/admin/dashboard` | ADMIN (aggregated only) |
| Admin | GET / PATCH | `/api/v1/admin/users`, `/api/v1/admin/users/{id}` | ADMIN |
| Admin | GET | `/api/v1/admin/uploads` | ADMIN (metadata only) |
| Admin | POST | `/api/v1/admin/uploads/{id}/inspect` | ADMIN (requires logged `reason`) |
| Admin | GET / POST | `/api/v1/admin/parsers`, `/api/v1/admin/parsers/synonyms` | ADMIN |
| Admin | GET / POST | `/api/v1/admin/models`, `/api/v1/admin/models/retrain` | ADMIN |
| Admin | GET | `/api/v1/admin/audit-logs?export=csv` | ADMIN |
| Admin | GET / PUT | `/api/v1/admin/settings` | ADMIN |
