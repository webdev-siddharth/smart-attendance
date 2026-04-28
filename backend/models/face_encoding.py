import uuid
from datetime import datetime
from sqlalchemy import Column, LargeBinary, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from db.base import Base
from models.user import GUID


class FaceEncoding(Base):
    __tablename__ = "face_encodings"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(GUID(), ForeignKey("users.id", ondelete="CASCADE"))
    encoding = Column(LargeBinary, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="face_encodings")