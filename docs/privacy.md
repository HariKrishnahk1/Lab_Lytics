# Privacy & Data Protection Notes

- **Encryption at rest:** Uploaded files and sensitive DB fields (`full_name_enc`, `original_filename_enc`, `lab_name_enc`, `raw_ocr_enc`, `parsed_rows_enc`, `value_numeric_enc`, `value_text_enc`) are encrypted with Fernet using `ENCRYPTION_KEY`.
- **Password handling:** User passwords are hashed with Argon2id. PDF passwords submitted for password-protected uploads are passed in memory for that single request only and **never stored** in the database, disk, or logs.
- **Log masking:** `app/core/logging.py` strips email local-parts and Bearer tokens from log output.
- **Retention & cascading deletion:** Deleting a report via `DELETE /api/v1/reports/{id}` removes the encrypted file from disk and cascades deletion to `extraction_runs` and `report_results`.
- **Admin separation:** Admins cannot read user report contents by default. Break-glass access requires a reason (>= 10 characters) written to the read-only `audit_logs` table.
- **Zero real patient data:** Only synthetic watermarked fixtures (`SYNTHETIC - NOT A REAL REPORT`) live in `tests/fixtures/synthetic/`. `.gitignore` and `scripts/check_no_real_uploads.py` block committing anything in `uploads/` or PDF/image files outside `tests/fixtures/synthetic/`.
- **No external paid/third-party APIs:** OCR, parsing, and statistical anomaly detection run 100% locally.
