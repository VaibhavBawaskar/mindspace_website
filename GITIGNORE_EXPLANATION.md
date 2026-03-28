# .gitignore Explanation for MindSpace Web

This file explains each section of the generated `.gitignore` and why those patterns are important.

## OS Files
- `.DS_Store`, `Thumbs.db`, `Desktop.ini`: operating system metadata files created by macOS/Windows. These are irrelevant to repository contents and should not be committed.

## Editor/IDE Files
- `.vscode/`, `.idea/`, `*.code-workspace`: IDE-specific settings and workspace state. These differ per developer and should remain local.

## Language Specific: Python
- `__pycache__/`, `*.pyc`, `venv/`: compiled Python caches and virtual environments. They are generated locally and can be large.
- `*.egg-info/`, `.eggs/`: packaging artifacts for distribution only.

## Framework Specific: Flask
- `instance/`, `*.db`, `*.sqlite3`: Flask instance folder and local db files. These may contain secrets and are environment-specific.

## Secrets & Security
- `.env`, `.env.*`: environment variable files may include API keys, credentials, and private values.
- `*.pem`, `*.key`, `*.crt`, `credentials*`, `secrets*`: certs and secret artifacts.
- `SECURITY_AUDIT_REPORT.md`: optional private report (if you want to keep it outside source control).

## Build Artifacts
- `build/`, `dist/`: build outputs not needed in code repository.

## Logs & Temporary Files
- `*.log`, `*.tmp`, `*.bak`: dynamically created files from execution or editors.

## Dependency and lock files not needed in repo
- `node_modules/`: Node dependencies are installed via package manager and should not be tracked.

## Docker
- `.docker/`, docker compose override files, volume directories: container artifacts and local Compose configs.

## CI/CD and caches
- `.cache/`, `.pytest_cache/`, `coverage/`, `.tox/`, `.nox/`: runtime caches and test coverage results.

## Misc
- `*.db`: local database files across paths.

---

These rules keep the repo clean, secure, and focused on source code, while preventing leakage of secrets and machine-specific files.