from typing import Optional, List
from uuid import UUID
from datetime import date, datetime
from pydantic import BaseModel


class AttendanceCreate(BaseModel):
    user_id: UUID
    confidence: Optional[float] = None
    marked_by: str = "desktop"
    session_date: Optional[date] = None


class AttendanceResponse(BaseModel):
    id: UUID
    user_id: UUID
    user_name: Optional[str] = None
    status: str
    confidence: Optional[float]
    marked_by: str
    session_date: date
    timestamp: datetime

    class Config:
        from_attributes = True


class AttendanceSummary(BaseModel):
    date: date
    total_users: int
    present: int
    absent: int
    late: int


class AttendanceExport(BaseModel):
    records: List[AttendanceResponse]
    total: int