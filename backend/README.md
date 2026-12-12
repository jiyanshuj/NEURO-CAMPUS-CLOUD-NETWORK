# Facial Recognition Attendance System

An intelligent attendance management system that uses facial recognition to automatically mark student attendance during classes. Built with FastAPI, face_recognition, and integrated with cloud services for robust and scalable deployment.

## 🎯 Project Overview

This system automates the attendance tracking process by:
- **Capturing student faces** during enrollment
- **Training ML models** to recognize individual students
- **Recognizing faces** in real-time during classes
- **Managing attendance sessions** with automatic absent marking
- **Generating reports** on attendance patterns and statistics

## 📋 Features

### Core Functionality
- **User Management**: Support for students, teachers, and guests
- **Face Enrollment**: Capture and store student face images
- **Face Recognition**: Real-time facial recognition for attendance marking
- **Attendance Sessions**: Create and manage class-based attendance sessions
- **Automatic Absent Marking**: Auto-marks students absent at session start
- **Attendance Reports**: Generate detailed attendance statistics and reports
- **Subject-based Tracking**: Track attendance per subject, section, and semester

### Advanced Features
- **Multi-face Recognition**: Recognize multiple students in a single image
- **Attendance History**: Track student attendance patterns over time
- **Low Attendance Alerts**: Identify students with attendance below threshold
- **Daily Reports**: Generate attendance reports for specific dates
- **Guest Management**: Support for guest attendance with temporary tokens

## 🏗️ Architecture

### Project Structure
```
backend/
├── main.py                 # FastAPI application and REST API endpoints
├── attendance.py           # Attendance session and marking logic
├── capture.py             # Image capture and cloud upload functionality
├── train.py               # Face model training and recognition
├── test.py                # Face recognition testing and validation
├── db.py                  # Database and Supabase integration
├── face_engine.py          # OpenCV YuNet + SFace engine (no CMake/dlib)
├── requirements.txt       # Python dependencies
├── .python-version         # Pinned Python 3.10 runtime for Render
├── test_attendance.py     # Unit tests for attendance module
├── test_connection.py     # Database connection tests
└── test.py                # Recognition model tests
```

### Technology Stack

**Backend Framework**
- FastAPI: Modern async web framework
- Uvicorn: ASGI server

**Face Recognition**
- OpenCV (`opencv-python-headless`): YuNet face detector + SFace 128-D recognizer (no CMake/dlib)
- Pillow & NumPy: Image decoding and numerical computing

**Cloud Services**
- Supabase: Database and file storage (PostgreSQL)
- Cloudinary: Image hosting and CDN

**Infrastructure**
- Render Free Tier (`render.yaml`): Native Python web service
- Python 3.10+: Runtime environment

## 📦 Dependencies

```
numpy>=1.24.3
opencv-python-headless>=4.8.1.78
pillow>=10.0.0
fastapi>=0.104.1
uvicorn[standard]>=0.24.0
python-multipart>=0.0.6
cloudinary>=1.36.0
supabase>=2.3.0
python-dotenv>=1.0.0
requests>=2.31.0
```

## 🚀 Getting Started

### Prerequisites
- Python 3.10 or higher
- Supabase account and credentials
- Cloudinary account and credentials

### Installation

1. **Clone the repository**
```bash
cd backend
```

2. **Create environment file** (.env)
```env
SUPABASE_URL=your_supabase_url
SUPABASE_KEY=your_supabase_key
CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_api_key
CLOUDINARY_API_SECRET=your_api_secret
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Run the application**
```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

### Expose with Ngrok (Optional)

To expose your local server to the internet for remote access:

1. **Install ngrok** (if not already installed)
```bash
# Download from https://ngrok.com/download
# Or use package manager
choco install ngrok  # Windows
brew install ngrok   # macOS
apt install ngrok    # Linux
```

2. **Open a new terminal** and start ngrok tunnel
```bash
ngrok http 8000
```

3. **Copy the public URL** provided by ngrok
```
Forwarding  https://xxxx-xxx-xxx-xxx.ngrok.io -> http://localhost:8000
```

Now your API is accessible publicly at the ngrok URL. Share this URL with frontend applications or external services that need to communicate with your backend.

**Note**: 
- Keep both terminals running (main app + ngrok)
- The ngrok URL changes each time you restart (unless you have a paid account)
- Useful for testing with mobile apps or remote frontends

### Deploy to Render (Free Tier)

1. Connect the repo to Render (`render.yaml` at repo root configures `rootDir: backend`, `plan: free`, Python `3.10.14`, and `/health`), or configure a **Web Service** manually:
   - **Root Directory**: `backend`
   - **Build Command**: `pip install --upgrade pip && pip install -r requirements.txt && python -c "from face_engine import check_engine_ready; assert check_engine_ready()"`
   - **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path**: `/health`
2. Add environment variables in Render (`SUPABASE_URL`, `SUPABASE_KEY`, `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`, `ALLOWED_ORIGINS`, `ENABLE_DEBUG_ENDPOINTS=false`).
3. Set `VITE_ATTENDANCE_API_URL` in Vercel to your Render service URL.

## 📡 API Endpoints

Live base URL: `https://neuro-campus-cloud-network.onrender.com`

### Status & Health
- `GET /` - API overview and version info
- `GET /health` - Service and database health check

### Registration
- `POST /register/student` - Register a student with face images
- `POST /register/teacher` - Register a teacher with face images
- `POST /register/guest` - Register a guest with face images and auto-generated token

### Face Recognition & Training
- `POST /train` - Train face recognition model for a section/year (or teachers when omitted)
- `POST /test` - Recognize a single face in an image
- `POST /test-multiple` - Recognize multiple faces in an image

### Attendance Sessions & Marking
- `POST /attendance/start-session` - Start a new attendance session
- `GET /attendance/active-session` - Get active session and records for a section
- `POST /attendance/end-session` - End an active session
- `POST /attendance/mark-present` - Mark a student present
- `POST /attendance/mark-absent` - Manually mark a student absent
- `POST /attendance/recognize-and-mark` - Recognize a face and mark attendance
- `POST /attendance/recognize-multiple-and-mark` - Recognize multiple faces and mark attendance

### Attendance Reports
- `GET /attendance/session/{session_id}` - Get attendance records for a session
- `GET /attendance/student/{enrollment_number}` - Get student attendance history
- `GET /attendance/subject-stats` - Get subject attendance statistics
- `GET /attendance/daily-report` - Get daily attendance report
- `GET /attendance/low-attendance` - Get low-attendance students
- `POST /attendance/update-summary` - Update attendance summary for a student

## 🔄 Workflow

### 1. Enrollment Phase
1. Student registers with multiple face images
2. Images are uploaded to Cloudinary
3. Image metadata stored in Supabase

### 2. Training Phase
1. Collect all enrolled student images for a section
2. Extract facial encodings using face_recognition library
3. Train ML model with encodings
4. Store model in Supabase storage

### 3. Attendance Phase
1. Teacher starts an attendance session
2. System automatically marks all section students as absent
3. Student stands before camera/takes photo
4. System recognizes student face
5. Attendance marked as present
6. Teacher ends session

### 4. Reporting Phase
1. Generate attendance statistics
2. Track low attendance students
3. Create daily/weekly/monthly reports

## 📊 Database Schema

### Key Tables
- **students**: Student enrollment data
- **teachers**: Teacher information
- **guests**: Guest user records
- **student_images**: Stored student photos
- **teacher_images**: Stored teacher photos
- **attendance_sessions**: Active/completed attendance sessions
- **attendance_records**: Individual student attendance marks
- **attendance_summary**: Aggregated attendance data
- **subjects**: Subject information
- **models_metadata**: Trained model information

## 🧪 Testing

Run the test suites:

```bash
# Test database connection
python test_connection.py

# Test attendance module
python test_attendance.py

# Test face recognition
python test.py
```

## ⚙️ Configuration

### Environment Variables
- `SUPABASE_URL`: Supabase project URL
- `SUPABASE_KEY`: Supabase API key
- `CLOUDINARY_CLOUD_NAME`: Cloudinary account name
- `CLOUDINARY_API_KEY`: Cloudinary API key
- `CLOUDINARY_API_SECRET`: Cloudinary API secret

### Key Functions

#### attendance.py
- `start_attendance_session()` - Initialize attendance session
- `end_attendance_session()` - Conclude session
- `mark_student_present()` - Mark student present
- `get_session_attendance()` - Retrieve session attendance
- `get_student_attendance_history()` - Get student history

#### train.py
- `train_face_model()` - Train recognition model
- `save_model()` - Persist model to storage

#### test.py
- `recognize_face()` - Recognize single face
- `recognize_multiple_faces()` - Recognize multiple faces

#### capture.py
- `upload_to_cloudinary()` - Upload images to CDN
- `download_from_cloudinary()` - Download stored images

## 🔐 Security Considerations

- Sensitive credentials stored in environment variables
- Secure image storage with Cloudinary CDN
- Database authentication via Supabase
- CORS middleware for cross-origin requests
- Input validation on all endpoints

## 📈 Performance Optimization

- Headless OpenCV for server environments (opencv-python-headless)
- Asynchronous FastAPI for high concurrency
- Cloudinary CDN for efficient image delivery
- Batch processing for multiple face recognition
- Model caching for reduced training time

## 🐛 Troubleshooting

### Common Issues

1. **Import Errors**: Ensure all dependencies are installed
   ```bash
   pip install -r requirements.txt
   ```

2. **Face Recognition Fails**: Verify image quality and lighting
   - Ensure faces are clearly visible
   - Good contrast and resolution recommended

3. **Database Connection Issues**: Check environment variables
   - Verify SUPABASE_URL and SUPABASE_KEY are correct
   - Test database connectivity with test_connection.py

4. **Cloudinary Upload Errors**: Validate credentials
   - Check CLOUDINARY_CLOUD_NAME, API_KEY, and API_SECRET
   - Ensure bucket permissions are correct

## 🚦 API Response Examples

### Successful Session Start
```json
{
  "session_id": "uuid-string",
  "teacher_id": "T001",
  "subject_id": 101,
  "section": "A",
  "semester": 4,
  "status": "active",
  "started_at": "2024-01-15T10:30:00",
  "students_marked_absent": 45
}
```

### Face Recognition Result
```json
{
  "recognized": true,
  "student_id": "S12345",
  "name": "John Doe",
  "confidence": 0.95,
  "enrollment_number": "CSE-2024-123"
}
```

## 📝 Future Enhancements

- Real-time WebSocket support for live attendance updates
- Mobile app integration
- Advanced analytics and ML-based attendance predictions
- Biometric data encryption
- Multi-modal recognition (facial + fingerprint)
- Scheduled automated reports
- Integration with student information system

## 📄 License

This project is part of a major academic initiative.

## 👥 Contributors

Developed as a comprehensive solution for educational attendance management.

## 📞 Support

For issues or questions, please check:
1. Environment configuration
2. Cloud service credentials
3. Test files for debugging
4. API documentation at `/docs` when server is running

---

**Last Updated**: February 2026
