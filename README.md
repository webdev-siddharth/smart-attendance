# AI Face Recognition Attendance System

A complete face recognition-based attendance management system with a PyQt6 desktop application and FastAPI backend.

## Features

- **Desktop Application (PyQt6)**
  - Live camera feed with real-time face recognition
  - User registration with face capture
  - Dashboard with today's attendance summary
  - Reports with date filtering and CSV export
  - Dark-themed professional UI

- **Backend (FastAPI)**
  - RESTful API with JWT authentication
  - PostgreSQL database with Alembic migrations
  - Face encoding storage and matching
  - Automatic absent marking via scheduler
  - WebSocket support for real-time updates
  - Mobile-ready API design

## Prerequisites

### Software Requirements
- Python 3.10+
- PostgreSQL 15+ (or Docker)
- CMake (for dlib on Windows)
- Git

### Windows-Specific Setup for dlib/face_recognition

dlib is notoriously difficult to install on Windows. Follow these steps carefully:

1. **Install Visual Studio Build Tools**
   - Download from: https://visualstudio.microsoft.com/downloads/#build-tools-for-visual-studio-2022
   - Select "Desktop development with C++"
   - Ensure "Windows 10 SDK" is included

2. **Install CMake**
   - Download from: https://cmake.org/download/
   - Add CMake to PATH during installation

3. **Install dlib pre-built binary**
   ```bash
   pip install dlib
   ```
   
4. **If the above fails, try:**
   ```bash
   pip install face-recognition --no-cache-dir
   ```

5. **Alternative: Use pre-built wheels**
   ```bash
   pip install dlib==19.24.4
   ```

## Project Structure

```
face-attendance-system/
├── backend/                 # FastAPI backend
│   ├── api/               # API routes
│   ├── core/              # Core functionality
│   ├── db/                # Database session
│   ├── models/            # SQLAlchemy models
│   ├── schemas/           # Pydantic schemas
│   ├── main.py            # Application entry point
│   ├── config.py          # Configuration
│   └── requirements.txt
├── desktop/               # PyQt6 desktop app
│   ├── ui/                # UI widgets
│   ├── threads/           # Background threads
│   ├── services/          # Business logic
│   ├── main.py            # Application entry point
│   └── requirements.txt
├── docker-compose.yml      # Docker setup
└── README.md
```

## Backend Setup

### Option 1: With Docker

1. Copy environment file:
   ```bash
   cd backend
   cp .env.example .env
   ```

2. Start services:
   ```bash
   docker-compose up -d
   ```

3. Initialize database:
   ```bash
   docker-compose exec backend alembic upgrade head
   ```

### Option 2: Without Docker

1. Create PostgreSQL database:
   ```sql
   CREATE DATABASE face_attendance;
   CREATE USER attendance_user WITH PASSWORD 'attendance_pass';
   GRANT ALL PRIVILEGES ON DATABASE face_attendance TO attendance_user;
   ```

2. Create virtual environment:
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # Windows: venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Configure environment:
   ```bash
   cp .env.example .env
   # Edit .env with your database credentials
   ```

5. Run database migrations:
   ```bash
   alembic upgrade head
   ```

6. Start the server:
   ```bash
   uvicorn main:app --reload --host 0.0.0.0 --port 8000
   ```

## Desktop Application Setup

1. Create virtual environment:
   ```bash
   cd desktop
   python -m venv venv
   source venv/bin/activate  # Windows: venv\Scripts\activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the application:
   ```bash
   python main.py
   ```

## First-Time Setup

### Create Admin User

Since there's no web UI to create the first user, use the API directly:

```python
import requests

# Create admin user
response = requests.post("http://localhost:8000/api/users/", json={
    "name": "Admin User",
    "email": "admin@example.com",
    "password": "admin123",
    "role": "admin"
}, headers={"Authorization": "Bearer <token>"})

# Or use curl:
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@example.com", "password": "admin123"}'
```

### Creating the First Admin via Python Script

Create a file `create_admin.py` in the backend directory:

```python
from db.session import SessionLocal
from models import User
from core import get_password_hash

db = SessionLocal()
try:
    # Check if admin exists
    existing = db.query(User).filter(User.email == "admin@attendance.com").first()
    if not existing:
        admin = User(
            name="System Admin",
            email="admin@attendance.com",
            hashed_password=get_password_hash("admin123"),
            role="admin"
        )
        db.add(admin)
        db.commit()
        print("Admin user created: admin@attendance.com / admin123")
    else:
        print("Admin already exists")
finally:
    db.close()
```

Run it:
```bash
python create_admin.py
```

## API Documentation

Once the backend is running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Key Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/auth/login` | POST | Login with email/password |
| `/api/auth/me` | GET | Get current user info |
| `/api/users/` | GET | List all users |
| `/api/users/` | POST | Create new user |
| `/api/users/{id}/encode-face` | POST | Upload face encoding |
| `/api/attendance/mark` | POST | Mark attendance |
| `/api/attendance/today` | GET | Get today's attendance |
| `/api/attendance/export` | GET | Export CSV |

## Usage

1. **Launch the desktop app**
2. **Login with admin credentials**
3. **Register users** via Register tab:
   - Fill in user details
   - Click "Create User"
   - Capture 3-5 face images
   - Click "Register Face"
4. **Mark attendance** via Dashboard:
   - Start camera
   - Position face in front of camera
   - System auto-recognizes and marks attendance
5. **View reports** via Reports tab:
   - Filter by date range
   - Export to CSV

## Mobile-Ready Features

The backend is designed to support React Native mobile apps:

- CORS allows all origins
- JWT authentication works identically
- `/api/attendance/mark` accepts `marked_by: "mobile"`
- Face encoding upload via multipart form data
- Consistent JSON response format

## Troubleshooting

### Camera not working
- Check if another application is using the camera
- Try changing `CAMERA_INDEX` in `desktop/config.py`

### Face not recognized
- Ensure good lighting
- Capture multiple face images during registration
- Check if encoding was uploaded successfully

### Database connection issues
- Verify PostgreSQL is running
- Check `.env` DATABASE_URL
- Ensure database exists

### dlib installation fails
- Install Visual Studio Build Tools with C++ workload
- Use pre-built dlib wheels
- Consider using Docker for backend instead

## License

MIT License