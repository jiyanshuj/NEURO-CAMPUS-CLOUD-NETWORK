from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import List, Literal, Optional
import json
import os
import re
import time
import secrets
from collections import defaultdict
from datetime import datetime
from urllib.parse import urlparse

from db import (
    create_guest,
    store_file_record,
    store_teacher_file, store_guest_file
)
from capture import (
    upload_to_cloudinary,
    generate_guest_token,
    validate_image,
    sanitize_path_segment,
    MAX_IMAGE_BYTES,
)
from train import train_face_model
from test import recognize_face, recognize_multiple_faces

# Import attendance functions
from attendance import (
    start_attendance_session,
    end_attendance_session,
    get_active_session,
    mark_student_present,
    mark_student_absent,
    get_session_attendance,
    get_student_attendance_history,
    get_subject_attendance_stats,
    get_daily_attendance_report,
    get_low_attendance_students,
    update_attendance_summary
)

def roman_to_int(roman: str) -> int:
    """
    Convert Roman numeral or digit string to integer (1-8).
    Supports I through VIII (1-8).
    """
    if roman is None:
        raise ValueError("Semester value is required. Must be 1-8 or I-VIII")
    roman_map = {
        'I': 1, 'II': 2, 'III': 3, 'IV': 4,
        'V': 5, 'VI': 6, 'VII': 7, 'VIII': 8
    }

    raw = str(roman).strip()
    roman_upper = raw.upper()

    try:
        val = int(raw)
    except ValueError:
        if roman_upper in roman_map:
            return roman_map[roman_upper]
        raise ValueError(f"Invalid semester value: {roman}. Must be 1-8 or I-VIII")

    if not 1 <= val <= 8:
        raise ValueError(f"Invalid semester value: {roman}. Must be 1-8 or I-VIII")
    return val


_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_SECTION_RE = re.compile(r"^[A-Za-z0-9_-]{1,20}$")
_EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,189}\.[^@\s]{2,24}$")
_PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,20}$")


def _parse_positive_int(value: Optional[str], default: int) -> int:
    try:
        parsed = int(value) if value is not None else default
        return parsed if parsed > 0 else default
    except (TypeError, ValueError):
        return default


def _validate_identifier(value: str, field_name: str, pattern: re.Pattern = _ID_RE) -> str:
    cleaned = (value or "").strip()
    if not cleaned or not pattern.fullmatch(cleaned):
        raise HTTPException(status_code=400, detail=f"Invalid {field_name} format")
    return cleaned


def _validate_non_empty_text(value: str, field_name: str, max_len: int = 120) -> str:
    cleaned = re.sub(r"[\x00-\x1f\x7f]", " ", value or "").strip()
    if not cleaned or len(cleaned) > max_len:
        raise HTTPException(status_code=400, detail=f"{field_name} must be between 1 and {max_len} characters")
    return cleaned


def _validate_optional_email(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > 254 or not _EMAIL_RE.fullmatch(cleaned):
        raise HTTPException(status_code=400, detail="Invalid email format")
    return cleaned


def _validate_optional_phone(value: Optional[str], field_name: str = "phone") -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if not _PHONE_RE.fullmatch(cleaned):
        raise HTTPException(status_code=400, detail=f"Invalid {field_name} format")
    return cleaned


def _validate_optional_amount(value: Optional[str], field_name: str) -> Optional[str]:
    if value is None:
        return None
    cleaned = str(value).strip()
    if not cleaned:
        return None
    try:
        num = float(cleaned)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"{field_name} must be a valid number")
    if num < 0 or num > 100_000_000:
        raise HTTPException(status_code=400, detail=f"{field_name} is out of valid range")
    return cleaned


def _validate_iso_date(value: Optional[str], field_name: str) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail=f"{field_name} must use YYYY-MM-DD format")
    return cleaned


def _validate_section_year_pair(section: str, year: str) -> tuple[str, str]:
    sec = (section or "").strip()
    yr = (year or "").strip()
    if not sec and not yr:
        return "", ""
    if not sec or not yr:
        raise HTTPException(status_code=400, detail="Both section and year must be provided together, or leave both empty for teachers")
    sec_clean = _validate_identifier(sec, "section", _SECTION_RE).upper()
    roman_to_int(yr)
    return sec_clean, yr


app = FastAPI(title="Face Recognition System with Attendance")

# Strict CORS configuration from environment
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,https://neuro-campus-73w8.vercel.app"
    ).split(",")
    if origin.strip()
]

ENABLE_DEBUG_ENDPOINTS = os.getenv("ENABLE_DEBUG_ENDPOINTS", "false").lower() == "true"
RATE_LIMIT_RPM = _parse_positive_int(os.getenv("RATE_LIMIT_RPM"), 120)
_rate_buckets: dict[str, list[float]] = defaultdict(list)
_JWKS_CACHE: dict[str, tuple[float, dict]] = {}
_JWKS_TTL_SEC = 600.0


def _is_allowed_clerk_issuer(issuer: str) -> bool:
    if not issuer:
        return False
    configured = os.getenv("CLERK_ISSUER", "").strip().rstrip("/")
    parsed = urlparse(issuer)
    if parsed.scheme != "https" or not parsed.netloc:
        return False
    if configured:
        return issuer.rstrip("/") == configured
    return parsed.netloc.endswith(".clerk.accounts.dev") or parsed.netloc.endswith(".clerk.com")


def _verify_clerk_jwt(token: str) -> bool:
    if not token:
        return False
    try:
        import jwt
        import requests

        unverified = jwt.decode(token, options={"verify_signature": False})
        issuer = (unverified.get("iss") or "").rstrip("/")
        if not _is_allowed_clerk_issuer(issuer):
            return False

        now = time.time()
        cached = _JWKS_CACHE.get(issuer)
        if cached and (now - cached[0]) < _JWKS_TTL_SEC:
            jwks = cached[1]
        else:
            jwks_resp = requests.get(f"{issuer}/.well-known/jwks.json", timeout=5)
            jwks_resp.raise_for_status()
            jwks = jwks_resp.json()
            _JWKS_CACHE[issuer] = (now, jwks)

        header = jwt.get_unverified_header(token)
        rsa_key = None
        for key in jwks.get("keys", []):
            if key.get("kid") == header.get("kid"):
                rsa_key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(key))
                break
        if not rsa_key:
            return False

        payload = jwt.decode(
            token,
            rsa_key,
            algorithms=["RS256"],
            issuer=issuer,
            options={"verify_aud": False},
        )
        return bool(payload.get("sub"))
    except Exception:
        return False


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    print(f"Unhandled error on {request.url.path}: {type(exc).__name__}")
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.middleware("http")
async def security_guard_middleware(request: Request, call_next):
    # API authentication: accepts ATTENDANCE_API_TOKEN (X-API-Key/Bearer) or Clerk RS256 JWT when CLERK_ISSUER is configured.
    required_token = (os.getenv("ATTENDANCE_API_TOKEN") or "").strip()
    clerk_issuer = (os.getenv("CLERK_ISSUER") or "").strip()
    require_auth = os.getenv("REQUIRE_AUTH", "false").lower() == "true"

    if request.url.path not in ("/", "/health") and request.method != "OPTIONS":
        if required_token or clerk_issuer or require_auth:
            api_key = (request.headers.get("X-API-Key") or "").strip()
            auth_header = request.headers.get("Authorization") or ""
            bearer = auth_header.split("Bearer ", 1)[1].strip() if auth_header.startswith("Bearer ") else ""

            authorized = False
            if required_token and (
                (api_key and secrets.compare_digest(api_key, required_token))
                or (bearer and secrets.compare_digest(bearer, required_token))
            ):
                authorized = True
            elif clerk_issuer and bearer and _verify_clerk_jwt(bearer):
                authorized = True

            if not authorized:
                return JSONResponse(status_code=401, content={"detail": "Unauthorized"})

    # Sliding-window per-IP rate limiting (prune inactive buckets to keep RAM flat)
    trust_proxy = os.getenv("TRUST_PROXY_HEADERS", "false").lower() == "true"
    forwarded_for = request.headers.get("X-Forwarded-For", "").split(",")[0].strip() if trust_proxy else ""
    client_ip = forwarded_for or (request.client.host if request.client else "unknown")
    now = time.time()
    if len(_rate_buckets) > 1000:
        stale_ips = [ip for ip, times in _rate_buckets.items() if not times or (now - times[-1]) >= 60.0]
        for ip in stale_ips:
            _rate_buckets.pop(ip, None)
    bucket = [ts for ts in _rate_buckets[client_ip] if now - ts < 60.0]
    if len(bucket) >= RATE_LIMIT_RPM:
        _rate_buckets[client_ip] = bucket
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
    bucket.append(now)
    _rate_buckets[client_ip] = bucket

    return await call_next(request)


# Register CORSMiddleware last so it runs outermost and wraps 401/429/error responses too
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key", "ngrok-skip-browser-warning"],
)


async def read_validated_image(image: UploadFile) -> bytes:
    """Read uploaded file with strict size limit and PIL image format verification."""
    data = await image.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded image exceeds 5 MB limit")
    if not validate_image(data):
        raise HTTPException(status_code=400, detail="Invalid or unsupported image format (JPEG/PNG/WEBP required)")
    return data

@app.get("/")
async def root():
    return {
        "message": "Face Recognition System API with Attendance", 
        "status": "running",
        "version": "2.0",
        "features": [
            "Student/Teacher/Guest Registration",
            "Face Recognition Training",
            "Face Recognition Testing",
            "Subject-based Attendance Management"
        ]
    }

# =====================================================
# REGISTRATION ENDPOINTS
# =====================================================

@app.post("/register/student")
async def register_student(
    name: str = Form(...),
    enrollment_number: str = Form(...),
    section: str = Form(...),
    year: str = Form(...),
    email: str = Form(None),
    mobile: str = Form(None),
    fees: str = Form(None),
    branch: str = Form("CS"),
    images: List[UploadFile] = File(...)
):
    """Register a new student with face images"""
    try:
        # Validate minimum images and fields
        if len(images) < 5 or len(images) > 20:
            raise HTTPException(status_code=400, detail="Between 5 and 20 images required")

        clean_name = _validate_non_empty_text(name, "name", 120)
        clean_enrollment = _validate_identifier(enrollment_number, "enrollment_number")
        clean_section = _validate_identifier(section, "section", _SECTION_RE).upper()
        clean_branch = _validate_identifier(branch, "branch", _SECTION_RE).upper()
        clean_email = _validate_optional_email(email) or f"{sanitize_path_segment(clean_enrollment)}@student.edu"
        clean_mobile = _validate_optional_phone(mobile, "mobile")
        clean_fees = _validate_optional_amount(fees, "fees")

        from db import supabase

        try:
            semester_int = roman_to_int(year)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        try:
            student_data = {
                "enrollment_number": clean_enrollment,
                "name": clean_name,
                "email": clean_email,
                "mobile_number": clean_mobile,
                "fees": clean_fees,
                "section": clean_section,
                "semester": semester_int,
                "branch": clean_branch
            }

            existing = supabase.table("students").select("enrollment_number").eq("enrollment_number", clean_enrollment).execute()

            if existing.data:
                result = supabase.table("students").update(student_data).eq("enrollment_number", clean_enrollment).execute()
                student = result.data[0] if result.data else None
            else:
                result = supabase.table("students").insert(student_data).execute()
                student = result.data[0] if result.data else None

        except Exception as db_error:
            print(f"Student registration DB error: {type(db_error).__name__}")
            raise HTTPException(status_code=400, detail="Failed to save student record")

        if not student:
            raise HTTPException(status_code=400, detail="Failed to create student record")

        folder_name = (
            f"{sanitize_path_segment(enrollment_number)}_"
            f"{sanitize_path_segment(branch)}_"
            f"{sanitize_path_segment(year)}_"
            f"{sanitize_path_segment(section)}"
        )

        uploaded_files = []
        for idx, image in enumerate(images):
            image_data = await read_validated_image(image)
            result = upload_to_cloudinary(
                image_data=image_data,
                folder=folder_name,
                filename=f"image_{idx}"
            )
            if result:
                store_file_record(
                    enrollment_number=enrollment_number.strip(),
                    file_type="face_image",
                    file_url=result['url'],
                    folder_path=folder_name
                )
                uploaded_files.append(result['url'])

        return {
            "success": True,
            "message": "Student registered successfully",
            "student": student,
            "images_uploaded": len(uploaded_files),
            "folder": folder_name
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Student registration error: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Registration failed")

@app.post("/register/teacher")
async def register_teacher(
    name: str = Form(...),
    teacher_id: str = Form(...),
    phone: str = Form(None),
    email: str = Form(None),
    salary: str = Form(None),
    images: List[UploadFile] = File(...)
):
    """Register a new teacher with face images"""
    try:
        if len(images) < 5 or len(images) > 20:
            raise HTTPException(status_code=400, detail="Between 5 and 20 images required")

        clean_name = _validate_non_empty_text(name, "name", 120)
        clean_teacher_id = _validate_identifier(teacher_id, "teacher_id")
        clean_phone = _validate_optional_phone(phone, "phone")
        clean_email = _validate_optional_email(email)
        clean_salary = _validate_optional_amount(salary, "salary")

        from db import supabase, store_teacher_file

        teacher_data = {
            "teacher_id": clean_teacher_id,
            "teacher_name": clean_name,
            "phone_number": clean_phone,
            "email": clean_email,
            "salary": clean_salary
        }

        teacher = None
        existing_by_id = supabase.table("teachers").select("teacher_id").eq("teacher_id", clean_teacher_id).execute()

        if existing_by_id and existing_by_id.data:
            try:
                result = supabase.table("teachers").update(teacher_data).eq("teacher_id", clean_teacher_id).execute()
                teacher = result.data[0] if result.data else None
            except Exception:
                raise HTTPException(status_code=400, detail="Failed to update teacher")
        else:
            if clean_email:
                existing_by_email = supabase.table("teachers").select("teacher_id").eq("email", clean_email).execute()

                if existing_by_email and existing_by_email.data:
                    existing_teacher = existing_by_email.data[0]
                    old_teacher_id = existing_teacher.get('teacher_id')

                    if old_teacher_id != clean_teacher_id:
                        try:
                            result = supabase.table("teachers").update(teacher_data).eq("email", clean_email).execute()
                            teacher = result.data[0] if result.data else None
                        except Exception:
                            raise HTTPException(status_code=400, detail="Failed to update teacher")
                    else:
                        result = supabase.table("teachers").update(teacher_data).eq("teacher_id", clean_teacher_id).execute()
                        teacher = result.data[0] if result.data else None
                else:
                    try:
                        result = supabase.table("teachers").insert(teacher_data).execute()
                        teacher = result.data[0] if result.data else None
                    except Exception:
                        raise HTTPException(status_code=400, detail="Failed to create teacher")
            else:
                try:
                    result = supabase.table("teachers").insert(teacher_data).execute()
                    teacher = result.data[0] if result.data else None
                except Exception:
                    raise HTTPException(status_code=400, detail="Failed to create teacher")

        if not teacher:
            raise HTTPException(status_code=400, detail="Failed to create or update teacher record")

        try:
            supabase.table("teacher_files").delete().eq("teacher_id", clean_teacher_id).execute()
        except Exception as delete_error:
            print(f"Warning: Could not delete old teacher images: {type(delete_error).__name__}")

        folder_name = f"teacher_{sanitize_path_segment(clean_teacher_id)}"
        uploaded_files = []

        for idx, image in enumerate(images):
            image_data = await read_validated_image(image)
            result = upload_to_cloudinary(
                image_data=image_data,
                folder=folder_name,
                filename=f"image_{idx}"
            )
            if result:
                store_teacher_file(
                    teacher_id=teacher_id.strip(),
                    file_type="teacher_face_image",
                    file_url=result['url'],
                    folder_path=folder_name
                )
                uploaded_files.append(result['url'])

        return {
            "success": True,
            "message": "Teacher registered successfully",
            "teacher": teacher,
            "images_uploaded": len(uploaded_files),
            "folder": folder_name
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Teacher registration error: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Teacher registration failed")

@app.post("/register/guest")
async def register_guest(
    name: str = Form(...),
    duration: int = Form(..., ge=1, le=365),
    images: List[UploadFile] = File(...)
):
    """Register a new guest with face images and auto-generate token"""
    try:
        if len(images) < 5 or len(images) > 20:
            raise HTTPException(status_code=400, detail="Between 5 and 20 images required")

        clean_name = _validate_non_empty_text(name, "name", 120)
        guest_token = generate_guest_token()

        guest = create_guest(
            guest_token=guest_token,
            name=clean_name,
            duration=duration
        )

        if not guest:
            raise HTTPException(status_code=400, detail="Failed to create guest record")

        folder_name = f"guest_{sanitize_path_segment(guest_token)}"

        uploaded_files = []
        for idx, image in enumerate(images):
            image_data = await read_validated_image(image)
            result = upload_to_cloudinary(
                image_data=image_data,
                folder=folder_name,
                filename=f"image_{idx}"
            )

            if result:
                store_guest_file(
                    guest_token=guest_token,
                    file_type="guest_face_image",
                    file_url=result['url'],
                    folder_path=folder_name
                )
                uploaded_files.append(result['url'])

        return {
            "success": True,
            "message": "Guest registered successfully",
            "guest": guest,
            "guest_token": guest_token,
            "images_uploaded": len(uploaded_files)
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Guest registration error: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Guest registration failed")

# =====================================================
# TRAINING ENDPOINTS
# =====================================================

@app.post("/train")
async def train_model(
    section: str = Form(''),  # Default to empty string
    year: str = Form('')      # Default to empty string
):
    """Train face recognition model for a specific section and year, or all teachers"""
    try:
        clean_section, clean_year = _validate_section_year_pair(section, year)

        if not clean_section and not clean_year:
            print("=== TEACHER TRAINING MODE ===")
        else:
            print(f"=== STUDENT TRAINING MODE: section={clean_section}, year={clean_year} ===")

        result = train_face_model(section=clean_section, year=clean_year)

        if result:
            entity_type = "teachers" if result.get('teachers_count') else "students"
            count = result.get('teachers_count', result.get('students_count', 0))

            if entity_type == "teachers":
                message = "Teacher model trained successfully"
            else:
                message = f"Model trained successfully for {clean_section} - Year {clean_year}"

            return {
                "success": True,
                "message": message,
                "model_path": result.get('model_path'),
                f"{entity_type}_trained": count,
                "encodings_count": result.get('encodings_count', 0)
            }
        else:
            if not clean_section and not clean_year:
                error_msg = "Teacher model training failed. Check if teachers with images exist."
            else:
                error_msg = f"Model training failed. Check if students with images exist for section {clean_section}, year {clean_year}."

            raise HTTPException(
                status_code=500,
                detail=error_msg
            )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Training error: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Training failed")

# =====================================================
# TESTING/RECOGNITION ENDPOINTS
# =====================================================

@app.post("/test")
async def test_recognition(
    image: UploadFile = File(...),
    section: str = Form(''),  # Changed from Form(...) to Form('')
    year: str = Form('')      # Changed from Form(...) to Form('')
):
    """Test face recognition on an image"""
    try:
        clean_section, clean_year = _validate_section_year_pair(section, year)
        image_data = await read_validated_image(image)
        result = recognize_face(
            image_data=image_data,
            section=clean_section,
            year=clean_year
        )
        return result

    except HTTPException:
        raise
    except Exception as e:
        print(f"Recognition error: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Recognition failed")

@app.post("/test-multiple")
async def test_multiple_recognition(
    image: UploadFile = File(...),
    section: str = Form(''),  # Changed from Form(...) to Form('')
    year: str = Form('')      # Changed from Form(...) to Form('')
):
    """Test face recognition for multiple faces in an image"""
    try:
        clean_section, clean_year = _validate_section_year_pair(section, year)
        image_data = await read_validated_image(image)
        results = recognize_multiple_faces(
            image_data=image_data,
            section=clean_section,
            year=clean_year
        )

        return {
            "success": True,
            "faces_detected": len(results),
            "faces": results
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Multiple recognition error: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Recognition failed")

# =====================================================
# ATTENDANCE SESSION ENDPOINTS
# =====================================================

@app.post("/attendance/start-session")
async def start_attendance(
    teacher_id: str = Form(...),
    subject_id: str = Form(...),
    section: str = Form(...),
    semester: str = Form(...),
    class_name: str = Form(...),
    duration_minutes: int = Form(60, ge=1, le=480)
):
    """
    Start a new attendance session
    Automatically marks all students as absent
    """
    try:
        clean_teacher_id = _validate_identifier(teacher_id, "teacher_id")
        clean_section = _validate_identifier(section, "section", _SECTION_RE).upper()
        clean_class_name = _validate_non_empty_text(class_name, "class_name", 64)
        raw_subject = _validate_identifier(subject_id, "subject_id")
        parsed_subject_id = int(raw_subject) if raw_subject.isdigit() else raw_subject
        if isinstance(parsed_subject_id, int) and parsed_subject_id <= 0:
            raise HTTPException(status_code=400, detail="subject_id must be positive")
        try:
            semester_int = roman_to_int(semester)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        session = start_attendance_session(
            teacher_id=clean_teacher_id,
            subject_id=parsed_subject_id,
            section=clean_section,
            semester=semester_int,
            class_name=clean_class_name,
            duration_minutes=duration_minutes
        )

        if session:
            return {
                "success": True,
                "message": "Attendance session started. All students marked as absent.",
                "session": session
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to start session - no session returned")

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in start_attendance endpoint: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Failed to start attendance session")


@app.get("/attendance/active-session")
async def get_active_attendance_session(
    section: str,
    semester: int = Query(..., ge=1, le=8),
    subject_id: Optional[int] = Query(None, ge=1)
):
    """
    Get the active attendance session for a section
    """
    try:
        clean_section = _validate_identifier(section, "section", _SECTION_RE).upper()
        session = get_active_session(clean_section, semester, subject_id)

        if session:
            records = get_session_attendance(session['session_id'])

            return {
                "success": True,
                "session": session,
                "attendance_records": records
            }
        else:
            return {
                "success": False,
                "message": "No active session found"
            }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in get_active_attendance_session: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/attendance/end-session")
async def end_attendance(
    session_id: str = Form(...)
):
    """
    End an active attendance session
    """
    try:
        clean_session_id = _validate_identifier(session_id, "session_id", _SESSION_ID_RE)
        success = end_attendance_session(clean_session_id)

        if success:
            return {
                "success": True,
                "message": "Attendance session ended"
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to end session")

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in end_attendance: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Internal server error")

# =====================================================
# ATTENDANCE MARKING ENDPOINTS
# =====================================================

@app.post("/attendance/mark-present")
async def mark_attendance_present(
    session_id: str = Form(...),
    enrollment_number: str = Form(...),
    confidence: float = Form(0.0, ge=0.0, le=1.0),
    marked_by: Literal["system", "manual", "teacher_override"] = Form("system")
):
    """
    Mark a student as present in an active session
    """
    try:
        clean_session_id = _validate_identifier(session_id, "session_id", _SESSION_ID_RE)
        clean_enrollment = _validate_identifier(enrollment_number, "enrollment_number")
        record = mark_student_present(
            session_id=clean_session_id,
            enrollment_number=clean_enrollment,
            confidence=confidence,
            marked_by=marked_by
        )

        if record:
            return {
                "success": True,
                "message": f"Student {clean_enrollment} marked present",
                "record": record
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to mark attendance")

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in mark_attendance_present: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/attendance/mark-absent")
async def mark_attendance_absent(
    session_id: str = Form(...),
    enrollment_number: str = Form(...)
):
    """
    Manually mark a student as absent (teacher override)
    """
    try:
        clean_session_id = _validate_identifier(session_id, "session_id", _SESSION_ID_RE)
        clean_enrollment = _validate_identifier(enrollment_number, "enrollment_number")
        record = mark_student_absent(clean_session_id, clean_enrollment)

        if record:
            return {
                "success": True,
                "message": f"Student {clean_enrollment} marked absent",
                "record": record
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to mark attendance")

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in mark_attendance_absent: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Internal server error")

# =====================================================
# LIVE ATTENDANCE WITH FACE RECOGNITION
# =====================================================

@app.post("/attendance/recognize-and-mark")
async def recognize_and_mark_attendance(
    image: UploadFile = File(...),
    section: str = Form(...),
    year: str = Form(...)
):
    """
    Recognize face and automatically mark attendance
    Combines face recognition with attendance marking
    """
    try:
        clean_section = _validate_identifier(section, "section", _SECTION_RE).upper()
        try:
            semester_int = roman_to_int(year)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        session = get_active_session(clean_section, semester_int)

        if not session:
            return {
                "success": False,
                "message": "No active attendance session. Teacher must start attendance first."
            }

        image_data = await read_validated_image(image)

        recognition_result = recognize_face(
            image_data=image_data,
            section=clean_section,
            year=year
        )
        
        # If face recognized, mark attendance
        if recognition_result.get('name') != 'Unknown':
            enrollment_number = recognition_result.get('id')
            confidence = recognition_result.get('confidence', 0.0)
            
            # Mark student present
            attendance_record = mark_student_present(
                session_id=session['session_id'],
                enrollment_number=enrollment_number,
                confidence=confidence,
                marked_by="system"
            )
            
            if attendance_record:
                return {
                    "success": True,
                    "message": f"Attendance marked for {recognition_result.get('name')}",
                    "recognition": recognition_result,
                    "attendance": attendance_record,
                    "status": attendance_record.get('status')  # 'present' or 'late'
                }
        
        return {
            "success": False,
            "message": "Face not recognized or not in database",
            "recognition": recognition_result
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in recognize and mark: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Attendance recognition failed")

@app.post("/attendance/recognize-multiple-and-mark")
async def recognize_multiple_and_mark_attendance(
    image: UploadFile = File(...),
    section: str = Form(...),
    year: str = Form(...)
):
    """
    Recognize multiple faces and mark attendance for all
    Useful for group photos or batch attendance
    """
    try:
        clean_section = _validate_identifier(section, "section", _SECTION_RE).upper()
        try:
            semester_int = roman_to_int(year)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        session = get_active_session(clean_section, semester_int)

        if not session:
            return {
                "success": False,
                "message": "No active attendance session"
            }

        image_data = await read_validated_image(image)

        recognition_results = recognize_multiple_faces(
            image_data=image_data,
            section=clean_section,
            year=year
        )
        
        marked_students = []
        
        # Mark attendance for each recognized face
        for result in recognition_results:
            if result.get('name') != 'Unknown':
                enrollment_number = result.get('id')
                confidence = result.get('confidence', 0.0)
                
                attendance_record = mark_student_present(
                    session_id=session['session_id'],
                    enrollment_number=enrollment_number,
                    confidence=confidence,
                    marked_by="system"
                )
                
                if attendance_record:
                    marked_students.append({
                        "name": result.get('name'),
                        "enrollment_number": enrollment_number,
                        "status": attendance_record.get('status'),
                        "confidence": confidence
                    })
        
        return {
            "success": True,
            "faces_detected": len(recognition_results),
            "students_marked": len(marked_students),
            "marked_students": marked_students
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in recognize multiple and mark: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Batch attendance recognition failed")

# =====================================================
# ATTENDANCE QUERY ENDPOINTS
# =====================================================

@app.get("/attendance/session/{session_id}")
async def get_session_attendance_records(session_id: str):
    """
    Get all attendance records for a specific session
    """
    try:
        clean_session_id = _validate_identifier(session_id, "session_id", _SESSION_ID_RE)
        records = get_session_attendance(clean_session_id)

        return {
            "success": True,
            "count": len(records),
            "records": records
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in get_session_attendance_records: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/attendance/student/{enrollment_number}")
async def get_student_attendance(
    enrollment_number: str,
    subject_id: Optional[int] = Query(None, ge=1),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    """
    Get attendance history for a student
    """
    try:
        clean_enrollment = _validate_identifier(enrollment_number, "enrollment_number")
        clean_start = _validate_iso_date(start_date, "start_date")
        clean_end = _validate_iso_date(end_date, "end_date")
        if clean_start and clean_end and clean_start > clean_end:
            raise HTTPException(status_code=400, detail="start_date cannot be after end_date")

        records = get_student_attendance_history(
            enrollment_number=clean_enrollment,
            subject_id=subject_id,
            start_date=clean_start,
            end_date=clean_end
        )

        total = len(records)
        present = sum(1 for r in records if r['status'] in ['present', 'late'])
        absent = sum(1 for r in records if r['status'] == 'absent')
        percentage = round(present / total * 100, 2) if total > 0 else 0.0

        return {
            "success": True,
            "enrollment_number": clean_enrollment,
            "statistics": {
                "total_classes": total,
                "present": present,
                "absent": absent,
                "percentage": percentage
            },
            "records": records
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in get_student_attendance: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/attendance/subject-stats")
async def get_subject_stats(
    section: str,
    semester: int = Query(..., ge=1, le=8),
    subject_id: int = Query(..., ge=1),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    """
    Get attendance statistics for a subject
    """
    try:
        clean_section = _validate_identifier(section, "section", _SECTION_RE).upper()
        clean_start = _validate_iso_date(start_date, "start_date")
        clean_end = _validate_iso_date(end_date, "end_date")
        if clean_start and clean_end and clean_start > clean_end:
            raise HTTPException(status_code=400, detail="start_date cannot be after end_date")

        stats = get_subject_attendance_stats(
            section=clean_section,
            semester=semester,
            subject_id=subject_id,
            start_date=clean_start,
            end_date=clean_end
        )

        return {
            "success": True,
            "section": clean_section,
            "semester": semester,
            "subject_id": subject_id,
            "statistics": stats
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in get_subject_stats: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/attendance/daily-report")
async def get_daily_report(
    date: str,
    section: Optional[str] = None
):
    """
    Get attendance report for a specific date
    """
    try:
        clean_date = _validate_iso_date(date, "date")
        clean_section = _validate_identifier(section, "section", _SECTION_RE).upper() if section else None
        report = get_daily_attendance_report(clean_date, clean_section)

        return {
            "success": True,
            "date": clean_date,
            "section": clean_section,
            "sessions": report
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in get_daily_report: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/attendance/low-attendance")
async def get_low_attendance_list(
    section: str,
    semester: int = Query(..., ge=1, le=8),
    subject_id: int = Query(..., ge=1),
    threshold: float = Query(75.0, ge=0.0, le=100.0)
):
    """
    Get students with attendance below threshold
    """
    try:
        clean_section = _validate_identifier(section, "section", _SECTION_RE).upper()
        students = get_low_attendance_students(
            section=clean_section,
            semester=semester,
            subject_id=subject_id,
            threshold=threshold
        )

        return {
            "success": True,
            "threshold": threshold,
            "count": len(students),
            "students": students
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in get_low_attendance_list: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/attendance/update-summary")
async def update_summary(
    enrollment_number: str = Form(...),
    subject_id: int = Form(..., ge=1),
    semester: int = Form(..., ge=1, le=8)
):
    """
    Manually trigger attendance summary update for a student
    """
    try:
        clean_enrollment = _validate_identifier(enrollment_number, "enrollment_number")
        update_attendance_summary(clean_enrollment, subject_id, semester)

        return {
            "success": True,
            "message": "Attendance summary updated"
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in update_summary: {type(e).__name__}")
        raise HTTPException(status_code=500, detail="Internal server error")

# =====================================================
# DEBUG ENDPOINTS
# =====================================================

def _require_debug_enabled():
    if not ENABLE_DEBUG_ENDPOINTS:
        raise HTTPException(status_code=404, detail="Not found")


@app.get("/debug/students")
async def debug_students(section: str = None, year: str = None):
    """Debug endpoint to check students in database (disabled by default)"""
    _require_debug_enabled()
    try:
        from db import get_all_students, get_students_by_section_year

        if section or year:
            clean_section, clean_year = _validate_section_year_pair(section or "", year or "")
            students = get_students_by_section_year(clean_section, clean_year)
            return {
                "section": clean_section,
                "year": clean_year,
                "count": len(students),
                "students": students
            }
        else:
            students = get_all_students()
            return {
                "total_count": len(students),
                "students": students
            }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/debug/teachers")
async def debug_teachers():
    """Debug endpoint to check teachers in database (disabled by default)"""
    _require_debug_enabled()
    try:
        from db import get_all_teachers

        teachers = get_all_teachers()
        return {
            "total_count": len(teachers),
            "teachers": teachers
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/debug/files")
async def debug_files(section: str = None, year: str = None):
    """Debug endpoint to check files in database (disabled by default)"""
    _require_debug_enabled()
    try:
        from db import get_images_by_section_year

        if section and year:
            clean_section, clean_year = _validate_section_year_pair(section, year)
            images = get_images_by_section_year(clean_section, clean_year)
            return {
                "section": clean_section,
                "year": clean_year,
                "count": len(images),
                "images": images
            }
        raise HTTPException(status_code=400, detail="Please provide both section and year parameters")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/debug/attendance-sessions")
async def debug_attendance_sessions(section: str = None, semester: Optional[int] = Query(None, ge=1, le=8)):
    """Debug endpoint to check attendance sessions (disabled by default)"""
    _require_debug_enabled()
    try:
        from db import supabase

        query = supabase.table("attendance_sessions").select("*")

        if section:
            clean_section = _validate_identifier(section, "section", _SECTION_RE).upper()
            query = query.eq("section", clean_section)

        if semester is not None:
            query = query.eq("semester", semester)

        result = query.order("start_time", desc=True).execute()

        return {
            "success": True,
            "count": len(result.data) if result.data else 0,
            "sessions": result.data if result.data else []
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/debug/subjects")
async def debug_subjects():
    """Debug endpoint to check subjects in database (disabled by default)"""
    _require_debug_enabled()
    try:
        from db import supabase

        result = supabase.table("subjects").select("*").execute()

        return {
            "success": True,
            "count": len(result.data) if result.data else 0,
            "subjects": result.data if result.data else []
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Internal server error")


# =====================================================
# HEALTH CHECK
# =====================================================

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        from db import health_check as db_health_check

        db_status = db_health_check()

        return {
            "status": "healthy" if db_status else "unhealthy",
            "database": "connected" if db_status else "disconnected",
            "timestamp": datetime.now().isoformat()
        }
    except Exception:
        return {
            "status": "unhealthy",
            "database": "error",
            "timestamp": datetime.now().isoformat()
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)