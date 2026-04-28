"""Initialize the database and create tables."""
from db.base import Base
from db.session import engine
from models import User, FaceEncoding, AttendanceLog


def init_db():
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully!")


if __name__ == "__main__":
    init_db()