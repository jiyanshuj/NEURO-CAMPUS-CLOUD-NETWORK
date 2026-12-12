# Security Policy

## Supported Scope

Security updates and patches apply to the active modules in the **NEURO CAMPUS Cloud Network** umbrella repository:

- `NEURO_CAMPUS/` (React + Vite hub portal, including `src/face-admin/`)
- `backend/` (FastAPI + OpenCV YuNet/SFace face-recognition attendance API)
- `AutoSlideX/` (React + FastAPI presentation generator)
- `PaperVista/` (React + FastAPI exam paper generator)
- `Resume Gen/` (React static resume builder)
- `Smart Career Guidance System/` (React + Flask career quiz platform)

## Secret & Environment Hygiene Rules

1. **Never commit `.env` files or real credentials.** Use `.env.example` files with placeholder values only.
2. **Server-side secrets stay server-side.** Only `VITE_*` / `NEXT_PUBLIC_*` public client identifiers may be exposed to browser bundles; `SUPABASE_SERVICE_KEY`, `CLERK_SECRET_KEY`, `GEMINI_API_KEY`, `CLOUDINARY_API_SECRET`, `ATTENDANCE_API_TOKEN`, and `SECRET_KEY` must remain exclusively in server environments.
3. **Rotate immediately on exposure.** If any credential is committed to git or logged, revoke and rotate it immediately and purge it from git history.
4. **Enforce backend & database isolation.** Production deployments must enable PostgreSQL Row-Level Security (RLS) on Supabase and configure `ATTENDANCE_API_TOKEN` / JWT verification on backend services rather than relying solely on frontend guards.

## Reporting a Vulnerability

If you discover a security vulnerability in any module of this project:

1. **Do not open a public GitHub issue** containing exploit details, credentials, or sensitive student/faculty data.
2. Report the finding privately to the project maintainer via GitHub Security Advisories or direct private contact (listed in `README.md`).
3. Include in your report:
   - Affected module, file path, and endpoint/component
   - Steps to reproduce or minimal proof-of-concept against a local/staging instance
   - Potential impact and any suggested remediation

## Handling & Disclosure Expectations

- Reports will be acknowledged and triaged based on severity (Critical/High prioritized ahead of Medium/Low).
- Please allow reasonable time to validate, patch, and rotate affected credentials before public disclosure.
- Do not perform automated scanning, load testing, or destructive testing against hosted demo or production deployments.
