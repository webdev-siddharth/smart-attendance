import os
from contextlib import asynccontextmanager
from datetime import date, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from db import engine, SessionLocal
from models import User, FaceEncoding, AttendanceLog
from api import auth_router, users_router, attendance_router, stream_router
from core import deserialize_encoding

scheduler = AsyncIOScheduler()
encoding_cache = {}


def reload_encoding_cache():
    """Reload all face encodings into cache."""
    global encoding_cache
    encoding_cache = {}
    db = SessionLocal()
    try:
        encodings = db.query(FaceEncoding).all()
        for enc in encodings:
            if enc.user_id not in encoding_cache:
                encoding_cache[enc.user_id] = []
            encoding_cache[enc.user_id].append(deserialize_encoding(enc.encoding))
    finally:
        db.close()


def get_encoding_cache():
    """Get the encoding cache."""
    return encoding_cache


async def mark_absent_daily():
    """Mark all unmarked users as absent at end of day."""
    db = SessionLocal()
    try:
        yesterday = date.today() - timedelta(days=1)
        
        marked_users = db.query(AttendanceLog.user_id).filter(
            AttendanceLog.session_date == yesterday
        ).all()
        marked_ids = [u[0] for u in marked_users]
        
        active_users = db.query(User).filter(
            User.is_active == True,
            User.id.notin_(marked_ids) if marked_ids else True
        ).all()
        
        for user in active_users:
            attendance = AttendanceLog(
                user_id=user.id,
                status="absent",
                confidence=None,
                marked_by="scheduler"
            )
            db.add(attendance)
        
        db.commit()
        print(f"Marked {len(active_users)} users as absent for {yesterday}")
    except Exception as e:
        print(f"Error in mark_absent_daily: {e}")
        db.rollback()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    reload_encoding_cache()
    
    os.makedirs("encodings", exist_ok=True)
    
    scheduler.add_job(
        mark_absent_daily,
        CronTrigger(hour=23, minute=59),
        id="mark_absent_daily",
        replace_existing=True
    )
    scheduler.start()
    
    yield
    
    scheduler.shutdown()


app = FastAPI(
    title="Face Attendance API",
    description="API for Face Recognition Attendance System",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api")
app.include_router(users_router, prefix="/api")
app.include_router(attendance_router, prefix="/api")
app.include_router(stream_router, prefix="/api")


@app.get("/")
def root():
    return {"message": "Face Attendance API", "version": "1.0.0"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/api/encoding-cache")
def get_cache():
    return {
        "success": True,
        "count": len(encoding_cache),
        "users": [str(uid) for uid in encoding_cache.keys()]
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)