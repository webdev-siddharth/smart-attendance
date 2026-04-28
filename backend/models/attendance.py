import uuid
from datetime import datetime, date
from sqlalchemy import Column, String, Float, Date, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from db.base import Base
from models.user import GUID


class AttendanceLog(Base):
    __tablename__ = "attendance_logs"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(20), default="present")
    confidence = Column(Float, nullable=True)
    marked_by = Column(String(20), default="desktop")
    session_date = Column(Date, default=date.today)
    timestamp = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="attendance_logs")