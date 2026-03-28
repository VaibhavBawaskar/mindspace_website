# MindSpace Web (Flask)

## Overview

MindSpace Web is a Flask-based mental health support application with user registration, login, consent workflow, multimedia upload (video and audio), admin dashboards, and AI chat. The backend is built on MongoDB via Flask-PyMongo and integrates Cloudinary for file storage.

## Features

- User registration and login
- Password reset via email (token-based)
- Role-based access: user, counselor, admin
- Consent capture flow before media access
- Video/audio upload and streaming via GridFS + Cloudinary
- Admin video + recordings management
- Secure staff registration API
- AI assistant endpoint (GROQ API call)
- Security hardening (CSRF, rate limiting, bcrypt, headers)

## Prerequisites

- Python 3.11+ (3.12 recommended)
- MongoDB Atlas or local instance
- Cloudinary account
- SMTP email account with app password

## Local Development Setup

### Quick Start (Linux/Mac)
```bash
git clone <repository-url>
cd mindspace-web
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your credentials
flask run
```

### Windows Setup
📖 **Detailed Windows setup guide**: [WINDOWS_SETUP_GUIDE.md](WINDOWS_SETUP_GUIDE.md)

### Environment Variables

Create a `.env` file in project root with:

```
SECRET_KEY=your-secret-key
MONGO_URI=mongodb+srv://<user>:<pass>@<cluster>/<dbname>?retryWrites=true&w=majority
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USE_SSL=False
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-app-password
CLOUD_NAME=your-cloudinary-cloud-name
API_KEY=your-cloudinary-api-key
API_SECRET=your-cloudinary-api-secret
GROQ_API_KEY=your-groq-api-key
SESSION_COOKIE_SAMESITE=Lax
SESSION_COOKIE_SECURE=True
```

## Install Dependencies

```bash
cd /home/shunya/Documents/vs-repo/mindspace_web
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run Locally

```bash
export FLASK_APP=app.py
export FLASK_ENV=production
flask run --host=0.0.0.0 --port=5000
```

or

```bash
python app.py
```

The app starts on `http://127.0.0.1:5000`.

## Deployment Notes

- Do not use `debug=True` in production.
- Use HTTPS (reverse proxy or load balancer).
- Keep `.env` out of source control; store secrets in a secret manager.
- Set `SESSION_COOKIE_SECURE=True` in production.

## Security Notes

- Bcrypt hashes are enforced.
- CSRF+rate limiting enabled.
- HTTP security headers are set on responses.
- File access is controlled by owner/admin checks.

## Quick Checks

- `python -m py_compile app.py`
- `pytest` (add tests as needed)
- Validate environment variables are present before startup.

## Project Structure

- `app.py` – application logic and routes
- `templates/` – HTML templates
- `static/` – static assets
- `requirements.txt` – dependency lock
- `SECURITY_AUDIT_REPORT.md` – audit summary and fixes

## Support

If you need enhancements (RBAC middleware, robust auth libs, structured API tests), drop an issue and we can extend this with centralized security flows.
