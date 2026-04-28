import csv
import io
from datetime import date, datetime, timedelta
from typing import Optional
from uuid import UUID
from io import StringIO
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from db import get_db
from models import User, AttendanceLog
from schemas import AttendanceCreate, AttendanceResponse, AttendanceSummary
from core import get_current_user

router = APIRouter(prefix="/attendance", tags=["Attendance"])


@router.post("/mark")
def mark_attendance(
    data: AttendanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Mark attendance for a user."""
    user = db.query(User).filter(User.id == data.user_id).first()
    if not user:
        return {
            "success": False,
            "message": "User not found"
        }
    
    if not user.is_active:
        return {
            "success": False,
            "message": "User is not active"
        }
    
    session_date = data.session_date or date.today()
    
    existing = db.query(AttendanceLog).filter(
        AttendanceLog.user_id == data.user_id,
        AttendanceLog.session_date == session_date
    ).first()
    
    if existing:
        return {
            "success": True,
            "data": {
                "id": str(existing.id),
                "user_id": str(existing.user_id),
                "status": existing.status,
                "confidence": existing.confidence,
                "marked_by": existing.marked_by,
                "session_date": existing.session_date.isoformat(),
                "timestamp": existing.timestamp.isoformat()
            },
            "message": "Attendance already marked"
        }
    
    attendance = AttendanceLog(
        user_id=data.user_id,
        status=data.status or "present",
        confidence=data.confidence,
        marked_by=data.marked_by,
        session_date=session_date
    )
    db.add(attendance)
    db.commit()
    db.refresh(attendance)
    
    return {
        "success": True,
        "data": {
            "id": str(attendance.id),
            "user_id": str(attendance.user_id),
            "status": attendance.status,
            "confidence": attendance.confidence,
            "marked_by": attendance.marked_by,
            "session_date": attendance.session_date.isoformat(),
            "timestamp": attendance.timestamp.isoformat()
        },
        "message": "Attendance marked successfully"
    }


@router.get("/today")
def get_today_attendance(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all attendance records for today."""
    today = date.today()
    
    records = db.query(AttendanceLog, User).join(User).filter(
        AttendanceLog.session_date == today
    ).order_by(AttendanceLog.timestamp.desc()).all()
    
    return {
        "success": True,
        "data": [
            {
                "id": str(a.id),
                "user_id": str(u.id),
                "user_name": u.name,
                "status": a.status,
                "confidence": a.confidence,
                "marked_by": a.marked_by,
                "session_date": a.session_date.isoformat(),
                "timestamp": a.timestamp.isoformat()
            }
            for a, u in records
        ],
        "total": len(records)
    }


@router.get("/")
def get_attendance(
    date_filter: Optional[date] = Query(None, alias="date"),
    user_id: Optional[UUID] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get paginated attendance logs with filters."""
    query = db.query(AttendanceLog, User).join(User)
    
    if date_filter:
        query = query.filter(AttendanceLog.session_date == date_filter)
    if user_id:
        query = query.filter(AttendanceLog.user_id == user_id)
    if status_filter:
        query = query.filter(AttendanceLog.status == status_filter)
    
    total = query.count()
    records = query.order_by(AttendanceLog.session_date.desc(), AttendanceLog.timestamp.desc()).offset(skip).limit(limit).all()
    
    return {
        "success": True,
        "data": [
            {
                "id": str(a.id),
                "user_id": str(u.id),
                "user_name": u.name,
                "status": a.status,
                "confidence": a.confidence,
                "marked_by": a.marked_by,
                "session_date": a.session_date.isoformat(),
                "timestamp": a.timestamp.isoformat()
            }
            for a, u in records
        ],
        "total": total,
        "page": skip // limit + 1,
        "pages": (total + limit - 1) // limit
    }


@router.get("/summary")
def get_summary(
    summary_date: date = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get attendance summary for a given date."""
    summary_date = summary_date or date.today()
    
    total_users = db.query(func.count(User.id)).filter(User.is_active == True).scalar()
    
    records = db.query(AttendanceLog).filter(
        AttendanceLog.session_date == summary_date
    ).all()
    
    present_count = sum(1 for r in records if r.status == "present")
    absent_count = sum(1 for r in records if r.status == "absent")
    late_count = sum(1 for r in records if r.status == "late")
    
    marked_count = present_count + absent_count + late_count
    
    return {
        "success": True,
        "data": {
            "date": summary_date.isoformat(),
            "total_users": total_users,
            "present": present_count,
            "absent": absent_count,
            "late": late_count,
            "unmarked": total_users - marked_count if total_users else 0
        }
    }


@router.post("/mark-absent")
def mark_absent(
    target_date: date = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Mark remaining users as absent for today (also called by scheduler)."""
    target_date = target_date or date.today()
    
    if current_user.role != "admin":
        return {
            "success": False,
            "message": "Admin only"
        }
    
    marked_users = db.query(AttendanceLog.user_id).filter(
        AttendanceLog.session_date == target_date
    ).all()
    marked_ids = [u[0] for u in marked_users]
    
    active_users = db.query(User).filter(
        User.is_active == True,
        User.id.notin_(marked_ids) if marked_ids else True
    ).all()
    
    count = 0
    for user in active_users:
        attendance = AttendanceLog(
            user_id=user.id,
            status="absent",
            confidence=None,
            marked_by="scheduler"
        )
        db.add(attendance)
        count += 1
    
    db.commit()
    
    return {
        "success": True,
        "message": f"Marked {count} users as absent"
    }


@router.get("/export")
def export_attendance(
    start_date: date = Query(...),
    end_date: date = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Export attendance as CSV for a date range."""
    records = db.query(AttendanceLog, User).join(User).filter(
        AttendanceLog.session_date >= start_date,
        AttendanceLog.session_date <= end_date
    ).order_by(AttendanceLog.session_date, AttendanceLog.timestamp).all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Name", "Email", "Status", "Confidence", "Marked By", "Timestamp"])
    
    for a, u in records:
        writer.writerow([
            a.session_date.isoformat(),
            u.name,
            u.email,
            a.status,
            f"{a.confidence:.2f}" if a.confidence else "N/A",
            a.marked_by,
            a.timestamp.isoformat()
        ])
    
    csv_content = output.getvalue()
    
    return {
        "success": True,
        "data": csv_content,
        "filename": f"attendance_{start_date}_{end_date}.csv"
    }