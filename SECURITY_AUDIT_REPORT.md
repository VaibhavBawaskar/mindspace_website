# Security Audit Report

## Project Overview

Portfolio project: Flask web app with MongoDB (Flask-PyMongo), file uploads (Cloudinary/GridFS), standard auth and role-based admin features.
Main file: `app.py`. Templates in `templates/`. Dependency file `requirements.txt`.

## Vulnerabilities Found

1. Hardcoded secrets (SECRET_KEY, MONGO_URI, Gmail credentials) in `app.py`.
   - risk: Critical
   - affected: `app.py`
   - explanation: Sensitive data exposed, possible credential leakage.

2. Debug mode enabled in production.
   - risk: High
   - affected: `app.py`
   - explanation: `/__debug__` can expose sensitive info.

3. Weak password handling (werkzeug hash without minimum complexity check, no bcrypt).  
   - risk: High
   - affected: `app.py`
   - explanation: insecure password scheme.

4. Role-based auth bypass via user-selected role at login form.
   - risk: Critical
   - affected: `app.py`
   - explanation: user can log in as admin by selecting role.

5. Missing CSRF protection on POST routes (user creation, consent, uploads, deletes).
   - risk: High
   - affected: `app.py`
   - explanation: CSRF attack surface.

6. Missing rate limiting for auth and API endpoints.
   - risk: Medium
   - affected: `app.py`
   - explanation: brute-force/abuse risk.

7. Insecure file streaming / IDOR for `/audio-letters/<file_id>`, `/audio-scenario/<file_id>`, `/video/<file_id>`.
   - risk: Critical
   - affected: `app.py`
   - explanation: any logged user could access others' files.

8. Insecure file upload validation (any mimetype, no size check, no type restrictions before Cloudinary upload).
   - risk: Medium
   - affected: `app.py`
   - explanation: risk of malware / DOS via large content.

9. Hostile Content Security Policy absent.
   - risk: Medium
   - affected: `app.py`
   - explanation: XSS mitigation missing.

10. `ask-ai` route uses external API without input sanitization and no key check.
   - risk: Medium
   - affected: `app.py`
   - explanation: external call abuse.

## Fixes Applied

- Replaced inline secrets with environment variables and mandatory checks.
- Disabled `debug=True` with `app.run(debug=False)`.
- Implemented CSRF via `Flask-WTF` `CSRFProtect(app)`.
- Introduced `Flask-Bcrypt` for password hashing and checks.
- Removed role selector trust from `/login`; role uses DB value only.
- Added input validation (email format, password length, role whitelist) for registration and staff register.
- Added Flask-Limiter global/per-route rate limits.
- Added secure cookie flags (`SESSION_COOKIE_SECURE`, `HTTPONLY`, `SAMESITE=Lax`).
- Added HTTP security headers via `after_request` (HSTS, CSP, X-Frame-Options, etc.).
- Added owner checks for file streaming (gridfs `metadata.user_id` + admin fallback).
- Added input content-type safe checks on uploads.
- Added safe external API guards in `/ask-ai`.
- Added `/logout` and improved session handling.

## Security Improvements

- Authentication protections with bcrypt and input validation.
- CSRF protection on all routes via `Flask-WTF`.
- Rate limiting on key endpoints.
- Role-based access control checks for `admin` routes.
- Secure cookie session settings.
- Content Security Policy and other headers.
- Defense in depth with file access verification.

## Dependency Updates

Updated `requirements.txt`:
- Flask-Bcrypt
- Flask-Limiter
- Flask-WTF
- (Maintained existing versions for core libs)

## Recommended Future Improvements

1. Use a dedicated authentication library (Flask-Login + Flask-Principal) for improved session management.
2. Add HTTPS enforcement with reverse proxy or `flask-talisman` usage.
3. Add automated dependency scanning (Snyk / GitHub Dependabot).
4. Add end-to-end tests for auth, RBAC, CSRF and file authorization.
5. Add rate limiting logging/alerting for abuse patterns.
6. Add secure storage for static AWS/Cloudinary credentials outside repository manager (vault).

