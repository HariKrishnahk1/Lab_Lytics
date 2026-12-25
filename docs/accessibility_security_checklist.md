# Accessibility & Security Checklist

## Accessibility (WCAG 2.1 AA Target)
- [x] Skip-to-main-content link on authenticated layouts.
- [x] Visible keyboard focus rings (`:focus-visible`) on interactive controls.
- [x] Explicit `<label htmlFor="...">` associations on forms, search bars, and table inputs.
- [x] `aria-label` on icon-only buttons (menu toggle, delete buttons, language switch).
- [x] `role="alert"` on errors/warnings, `role="status"` on loading/confirmation states, `role="note"` on the safety disclaimer banner.
- [x] High-contrast color palette (brand teal `#0f766e` on white, amber-950 on amber-50, slate-900 text).
- [x] Responsive navigation drawer and horizontal scroll wrappers on dense data tables.
- [x] Language switcher scaffold (`en` default, `ta` Tamil preview) updating `document.documentElement.lang`.

## Security
- [x] Argon2id password hashing + JWT access tokens + rotating refresh tokens stored hashed in DB.
- [x] Account lockout after repeated failed sign-in attempts (`MAX_FAILED_LOGIN_ATTEMPTS`, `ACCOUNT_LOCKOUT_MINUTES`).
- [x] Strict RBAC dependencies (`require_admin`, `get_current_user`) + owner-only resource checks.
- [x] Upload validation: extension allow-list + MIME type + magic-byte signature + size/page limits + corruption check + pluggable malware-scan hook (`NoOp` default, `ClamAV` stub).
- [x] Password-protected PDFs detected (`PASSWORD_REQUIRED`), never cracked, password never stored.
- [x] Randomized filenames stored outside web root + Fernet encryption at rest.
- [x] Security response headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`).
- [x] Log masking filter for emails & Bearer tokens.
- [x] Read-only, CSV-exportable audit log including admin break-glass reasons.
- [x] Pre-commit guard blocking `uploads/` and non-synthetic PDFs/images.
- [ ] Production TLS/HTTPS termination via reverse proxy (Caddy/Nginx + Let's Encrypt — documented in `docker-compose.yml`).
- [ ] Enable `MALWARE_SCANNER_BACKEND=clamav` with a live `clamd` daemon in production.
- [ ] Replace dev keys in `.env` with strong random `JWT_SECRET_KEY` and `ENCRYPTION_KEY`.
