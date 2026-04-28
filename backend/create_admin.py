"""Create initial admin user for the Face Attendance System."""
from db.session import SessionLocal
from models import User
from core import get_password_hash

def create_admin():
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == "admin@attendance.com").first()
        if existing:
            print("Admin user already exists!")
            print(f"  Email: admin@attendance.com")
            print("  Password: admin123")
            return
        
        admin = User(
            name="System Administrator",
            email="admin@attendance.com",
            hashed_password=get_password_hash("admin123"),
            role="admin"
        )
        db.add(admin)
        db.commit()
        print("Admin user created successfully!")
        print("  Email: admin@attendance.com")
        print("  Password: admin123")
    except Exception as e:
        print(f"Error creating admin: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    create_admin()