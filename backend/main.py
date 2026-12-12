from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import List, Optional
import os
import time
import secrets
from collections import defaultdict
from datetime import datetime
import uuid

from db import (
    create_student, create_teacher, create_guest,
    get_student_images, store_file_record,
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
    Convert Roman numeral to integer
    Supports I through VIII (1-8)
    """
    roman_map = {
        'I': 1, 'II': 2, 'III': 3, 'IV': 4,
        'V': 5, 'VI': 6, 'VII': 7, 'VIII': 8
    }
    
    # Handle both uppercase and lowercase
    roman_upper = roman.upper().strip()
    
    # If it's already a number, return it
    try:
        return int(roman)
    except ValueError:
        pass
    
    # Convert Roman numeral
    if roman_upper in roman_map:
        return roman_map[roman_upper]
    
    raise ValueError(f"Invalid semester value: {roman}. Must be 1-8 or I-VIII")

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
RATE_LIMIT_RPM = int(os.getenv("RATE_LIMIT_RPM", "120"))
_rate_buckets: dict[str, list[float]] = defaultdict(list)


@app.middleware("http")
async def security_guard_middleware(request: Request, call_next):
    # Optional API token enforcement when ATTENDANCE_API_TOKEN is configured
    required_token = os.getenv("ATTENDANCE_API_TOKEN")
    if required_token and request.url.path not in ("/", "/health") and request.method != "OPTIONS":
        provided = request.headers.get("X-API-Key") or ""
        auth_header = request.headers.get("Authorization") or ""
        if auth_header.startswith("Bearer "):
            provided = auth_header.split("Bearer ", 1)[1]
        if not secrets.compare_digest(provided, required_token):
            return JSONResponse(status_code=401, content={"detail": "Unauthorized"})

    # Sliding-window per-IP rate limiting (prune inactive buckets to keep RAM flat)
    client_ip = request.client.host if request.client else "unknown"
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
        # Validate minimum images
        if len(images) < 5 or len(images) > 20:
            raise HTTPException(status_code=400, detail="Between 5 and 20 images required")

        if not email:
            email = f"{sanitize_path_segment(enrollment_number)}@student.edu"

        from db import supabase

        try:
            semester_int = roman_to_int(year)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        try:
            student_data = {
                "enrollment_number": enrollment_number.strip(),
                "name": name.strip(),
                "email": email.strip(),
                "mobile_number": mobile,
                "fees": fees,
                "section": section.strip().upper(),
                "semester": semester_int,
                "branch": branch.strip().upper()
            }

            existing = supabase.table("students").select("enrollment_number").eq("enrollment_number", enrollment_number.strip()).execute()

            if existing.data:
                result = supabase.table("students").update(student_data).eq("enrollment_number", enrollment_number.strip()).execute()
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

        from db import supabase, store_teacher_file

        teacher_data = {
            "teacher_id": teacher_id.strip(),
            "teacher_name": name.strip(),
            "phone_number": phone,
            "email": email,
            "salary": salary
        }

        teacher = None
        existing_by_id = supabase.table("teachers").select("teacher_id").eq("teacher_id", teacher_id.strip()).execute()

        if existing_by_id and existing_by_id.data:
            try:
                result = supabase.table("teachers").update(teacher_data).eq("teacher_id", teacher_id.strip()).execute()
                teacher = result.data[0] if result.data else None
            except Exception:
                raise HTTPException(status_code=400, detail="Failed to update teacher")
        else:
            if email:
                existing_by_email = supabase.table("teachers").select("teacher_id").eq("email", email).execute()

                if existing_by_email and existing_by_email.data:
                    existing_teacher = existing_by_email.data[0]
                    old_teacher_id = existing_teacher.get('teacher_id')

                    if old_teacher_id != teacher_id.strip():
                        try:
                            result = supabase.table("teachers").update(teacher_data).eq("email", email).execute()
                            teacher = result.data[0] if result.data else None
                        except Exception:
                            raise HTTPException(status_code=400, detail="Failed to update teacher")
                    else:
                        result = supabase.table("teachers").update(teacher_data).eq("teacher_id", teacher_id.strip()).execute()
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
            supabase.table("teacher_files").delete().eq("teacher_id", teacher_id.strip()).execute()
        except Exception as delete_error:
            print(f"Warning: Could not delete old teacher images: {type(delete_error).__name__}")

        folder_name = f"teacher_{sanitize_path_segment(teacher_id)}"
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
    duration: int = Form(...),
    images: List[UploadFile] = File(...)
):
    """Register a new guest with face images and auto-generate token"""
    try:
        if len(images) < 5 or len(images) > 20:
            raise HTTPException(status_code=400, detail="Between 5 and 20 images required")

        guest_token = generate_guest_token()

        guest = create_guest(
            guest_token=guest_token,
            name=name.strip(),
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
        # Debug logging
        print(f"Received training request:")
        print(f"  Section: '{section}'")
        print(f"  Year: '{year}'")

        # Check if this is teacher training (empty section and year)
        if not section or not year or section.strip() == '' or year.strip() == '':
            print("=== TEACHER TRAINING MODE ===")
            print("Empty section/year detected - training teacher model")
        else:
            print(f"=== STUDENT TRAINING MODE ===")
            print(f"Training for section={section}, year={year}")

        # Call train function (it will detect empty strings and route accordingly)
        result = train_face_model(section=section, year=year)

        if result:
            # Check if this was teacher or student training
            entity_type = "teachers" if result.get('teachers_count') else "students"
            count = result.get('teachers_count', result.get('students_count', 0))

            if entity_type == "teachers":
                message = f"Teacher model trained successfully"
            else:
                message = f"Model trained successfully for {section} - Year {year}"

            return {
                "success": True,
                "message": message,
                "model_path": result.get('model_path'),
                f"{entity_type}_trained": count,
                "encodings_count": result.get('encodings_count', 0)
            }
        else:
            # Determine error message based on training type
            if not section or not year or section.strip() == '' or year.strip() == '':
                error_msg = "Teacher model training failed. Check if teachers with images exist."
            else:
                error_msg = f"Model training failed. Check if students with images exist for section {section}, year {year}."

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
        image_data = await read_validated_image(image)
        result = recognize_face(
            image_data=image_data,
            section=section,
            year=year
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
        image_data = await read_validated_image(image)
        results = recognize_multiple_faces(
            image_data=image_data,
            section=section,
            year=year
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
    duration_minutes: int = Form(60)
):
    """
    Start a new attendance session
    Automatically marks all students as absent
    """
    try:
        parsed_subject_id = int(subject_id) if str(subject_id).strip().isdigit() else str(subject_id).strip()
        try:
            semester_int = roman_to_int(semester)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        print(f"\n=== API: Starting Attendance ===")
        print(f"Received: teacher_id={teacher_id}, subject_id={parsed_subject_id}, section={section}, semester={semester_int}")
        
        session = start_attendance_session(
            teacher_id=teacher_id,
            subject_id=parsed_subject_id,
            section=section,
            semester=semester_int,
            class_name=class_name,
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
    semester: int,
    subject_id: Optional[int] = None
):
    """
    Get the active attendance session for a section
    """
    try:
        session = get_active_session(section, semester, subject_id)
        
        if session:
            # Get attendance records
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
            
    except Exception as e:
        raise HTTPException(status_code=500, detail="Internal server error")

@app.post("/attendance/end-session")
async def end_attendance(
    session_id: str = Form(...)
):
    """
    End an active attendance session
    """
    try:
        success = end_attendance_session(session_id)
        
        if success:
            return {
                "success": True,
                "message": "Attendance session ended"
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to end session")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail="Internal server error")

# =====================================================
# ATTENDANCE MARKING ENDPOINTS
# =====================================================

@app.post("/attendance/mark-present")
async def mark_attendance_present(
    session_id: str = Form(...),
    enrollment_number: str = Form(...),
    confidence: float = Form(0.0),
    marked_by: str = Form("system")
):
    """
    Mark a student as present in an active session
    """
    try:
        record = mark_student_present(
            session_id=session_id,
            enrollment_number=enrollment_number,
            confidence=confidence,
            marked_by=marked_by
        )
        
        if record:
            return {
                "success": True,
                "message": f"Student {enrollment_number} marked present",
                "record": record
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to mark attendance")
            
    except Exception as e:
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
        record = mark_student_absent(session_id, enrollment_number)
        
        if record:
            return {
                "success": True,
                "message": f"Student {enrollment_number} marked absent",
                "record": record
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to mark attendance")
            
    except Exception as e:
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
        # Get active session
        try:
            semester_int = roman_to_int(year)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        session = get_active_session(section, semester_int)
        
        if not session:
            return {
                "success": False,
                "message": "No active attendance session. Teacher must start attendance first."
            }
        
        # Read validated image data
        image_data = await read_validated_image(image)

        # Perform face recognition
        recognition_result = recognize_face(
            image_data=image_data,
            section=section,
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
        # Get active session
        try:
            semester_int = roman_to_int(year)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        session = get_active_session(section, semester_int)
        
        if not session:
            return {
                "success": False,
                "message": "No active attendance session"
            }
        
        # Read validated image data
        image_data = await read_validated_image(image)

        # Recognize all faces
        recognition_results = recognize_multiple_faces(
            image_data=image_data,
            section=section,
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
        records = get_session_attendance(session_id)
        
        return {
            "success": True,
            "count": len(records),
            "records": records
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/attendance/student/{enrollment_number}")
async def get_student_attendance(
    enrollment_number: str,
    subject_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    """
    Get attendance history for a student
    """
    try:
        records = get_student_attendance_history(
            enrollment_number=enrollment_number,
            subject_id=subject_id,
            start_date=start_date,
            end_date=end_date
        )
        
        # Calculate statistics
        total = len(records)
        present = sum(1 for r in records if r['status'] in ['present', 'late'])
        absent = sum(1 for r in records if r['status'] == 'absent')
        percentage = round(present / total * 100, 2) if total > 0 else 0.0
        
        return {
            "success": True,
            "enrollment_number": enrollment_number,
            "statistics": {
                "total_classes": total,
                "present": present,
                "absent": absent,
                "percentage": percentage
            },
            "records": records
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/attendance/subject-stats")
async def get_subject_stats(
    section: str,
    semester: int,
    subject_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    """
    Get attendance statistics for a subject
    """
    try:
        stats = get_subject_attendance_stats(
            section=section,
            semester=semester,
            subject_id=subject_id,
            start_date=start_date,
            end_date=end_date
        )
        
        return {
            "success": True,
            "section": section,
            "semester": semester,
            "subject_id": subject_id,
            "statistics": stats
        }
        
    except Exception as e:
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
        report = get_daily_attendance_report(date, section)
        
        return {
            "success": True,
            "date": date,
            "section": section,
            "sessions": report
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/attendance/low-attendance")
async def get_low_attendance_list(
    section: str,
    semester: int,
    subject_id: int,
    threshold: float = 75.0
):
    """
    Get students with attendance below threshold
    """
    try:
        students = get_low_attendance_students(
            section=section,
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
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Internal server error")

@app.post("/attendance/update-summary")
async def update_summary(
    enrollment_number: str = Form(...),
    subject_id: int = Form(...),
    semester: int = Form(...)
):
    """
    Manually trigger attendance summary update for a student
    """
    try:
        update_attendance_summary(enrollment_number, subject_id, semester)
        
        return {
            "success": True,
            "message": "Attendance summary updated"
        }
        
    except Exception as e:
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

        if section and year:
            students = get_students_by_section_year(section, year)
            return {
                "section": section,
                "year": year,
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
            images = get_images_by_section_year(section, year)
            return {
                "section": section,
                "year": year,
                "count": len(images),
                "images": images
            }
        else:
            return {"error": "Please provide section and year parameters"}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/debug/attendance-sessions")
async def debug_attendance_sessions(section: str = None, semester: int = None):
    """Debug endpoint to check attendance sessions (disabled by default)"""
    _require_debug_enabled()
    try:
        from db import supabase

        query = supabase.table("attendance_sessions").select("*")

        if section:
            query = query.eq("section", section.upper())

        if semester:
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