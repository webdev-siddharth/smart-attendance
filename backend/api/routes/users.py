import os
import cv2
import numpy as np
from io import BytesIO
from typing import Optional, List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_
from db import get_db
from models import User, FaceEncoding
from schemas import UserCreate, UserUpdate, UserResponse
from core import get_password_hash, get_current_user, require_admin, encode_face, serialize_encoding, deserialize_encoding
from config import ENCODINGS_DIR

router = APIRouter(prefix="/users", tags=["Users"])

encoding_cache: dict = {}


def reload_encoding_cache(db: Session):
    """Reload all face encodings into cache."""
    global encoding_cache
    encoding_cache = {}
    encodings = db.query(FaceEncoding).all()
    for enc in encodings:
        if enc.user_id not in encoding_cache:
            encoding_cache[enc.user_id] = []
        encoding_cache[enc.user_id].append(deserialize_encoding(enc.encoding))


def get_encoding_cache() -> dict:
    """Get the encoding cache."""
    return encoding_cache


@router.get("/")
def list_users(
    role: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """List all users (admin only)."""
    query = db.query(User)
    
    if role:
        query = query.filter(User.role == role)
    
    if search:
        query = query.filter(or_(
            User.name.ilike(f"%{search}%"),
            User.email.ilike(f"%{search}%")
        ))
    
    total = query.count()
    users = query.offset(skip).limit(limit).all()
    
    return {
        "success": True,
        "data": [
            {
                "id": str(u.id),
                "name": u.name,
                "email": u.email,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": u.created_at.isoformat()
            }
            for u in users
        ],
        "total": total
    }


@router.post("/")
def create_user(
    user_data: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Create a new user (admin only)."""
    existing = db.query(User).filter(User.email == user_data.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    hashed = get_password_hash(user_data.password)
    user = User(
        name=user_data.name,
        email=user_data.email,
        hashed_password=hashed,
        role=user_data.role
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return {
        "success": True,
        "data": {
            "id": str(user.id),
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "created_at": user.created_at.isoformat()
        },
        "message": "User created successfully"
    }


@router.get("/encodings")
def get_all_encodings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all face encodings for the desktop app cache."""
    from sqlalchemy import select
    stmt = select(User)
    db_users = db.execute(stmt).scalars().all()
    user_names = {u.id: u.name for u in db_users}
    
    result = []
    for user_id, encodings in encoding_cache.items():
        for enc in encodings:
            result.append({
                "user_id": str(user_id),
                "user_name": user_names.get(user_id, "Unknown"),
                "encoding": enc.tolist()
            })
    
    return {
        "success": True,
        "data": result,
        "count": len(result)
    }


@router.get("/{user_id}")
def get_user(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get a single user by ID."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return {
        "success": True,
        "data": {
            "id": str(user.id),
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "created_at": user.created_at.isoformat()
        }
    }


@router.put("/{user_id}")
def update_user(
    user_id: UUID,
    user_data: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update user info."""
    if current_user.role != "admin" and str(current_user.id) != str(user_id):
        raise HTTPException(status_code=403, detail="Not authorized")
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user_data.name is not None:
        user.name = user_data.name
    if user_data.email is not None:
        existing = db.query(User).filter(User.email == user_data.email, User.id != user_id).first()
        if existing:
            raise HTTPException(status_code=400, detail="Email already in use")
        user.email = user_data.email
    if user_data.role is not None:
        if current_user.role != "admin":
            raise HTTPException(status_code=403, detail="Only admin can change role")
        user.role = user_data.role
    if user_data.is_active is not None:
        if current_user.role != "admin":
            raise HTTPException(status_code=403, detail="Only admin can activate/deactivate users")
        user.is_active = user_data.is_active
    
    db.commit()
    db.refresh(user)
    
    return {
        "success": True,
        "data": {
            "id": str(user.id),
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "created_at": user.created_at.isoformat()
        },
        "message": "User updated successfully"
    }


@router.delete("/{user_id}")
def delete_user(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Soft delete a user (set is_active=False)."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    user.is_active = False
    db.commit()
    
    if user_id in encoding_cache:
        del encoding_cache[user_id]
    
    return {
        "success": True,
        "message": "User deactivated successfully"
    }


@router.post("/{user_id}/encode-face")
async def encode_face_route(
    user_id: UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Upload face image(s) and store encoding."""
    if current_user.role != "admin" and str(current_user.id) != str(user_id):
        raise HTTPException(status_code=403, detail="Not authorized")
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if image is None:
        raise HTTPException(status_code=400, detail="Invalid image file")
    
    encoding = encode_face(image)
    if encoding is None:
        raise HTTPException(status_code=400, detail="No face detected in the image")
    
    encoding_bytes = serialize_encoding(encoding)
    
    face_encoding = FaceEncoding(
        user_id=user_id,
        encoding=encoding_bytes
    )
    db.add(face_encoding)
    
    db.query(FaceEncoding).filter(
        FaceEncoding.user_id == user_id,
        FaceEncoding.id != face_encoding.id
    ).delete()
    
    db.commit()
    
    reload_encoding_cache(db)
    
    return {
        "success": True,
        "message": "Face encoding stored successfully",
        "confidence": float(1.0)
    }


@router.post("/{user_id}/encode-face-multiple")
async def encode_face_multiple_route(
    user_id: UUID,
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Upload multiple face images and store average encoding."""
    if current_user.role != "admin" and str(current_user.id) != str(user_id):
        raise HTTPException(status_code=403, detail="Not authorized")
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    encodings_list = []
    
    for file in files:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if image is not None:
            encoding = encode_face(image)
            if encoding is not None:
                encodings_list.append(encoding)
    
    if not encodings_list:
        raise HTTPException(status_code=400, detail="No valid faces detected in any of the images")
    
    avg_encoding = np.mean(encodings_list, axis=0)
    
    encoding_bytes = serialize_encoding(avg_encoding)
    
    db.query(FaceEncoding).filter(FaceEncoding.user_id == user_id).delete()
    
    face_encoding = FaceEncoding(
        user_id=user_id,
        encoding=encoding_bytes
    )
    db.add(face_encoding)
    db.commit()
    
    reload_encoding_cache(db)
    
    return {
        "success": True,
        "message": f"Stored encoding from {len(encodings_list)} faces",
        "count": len(encodings_list)
    }


@router.delete("/{user_id}/encoding")
def delete_encoding(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Remove face encoding for user."""
    if current_user.role != "admin" and str(current_user.id) != str(user_id):
        raise HTTPException(status_code=403, detail="Not authorized")
    
    db.query(FaceEncoding).filter(FaceEncoding.user_id == user_id).delete()
    db.commit()
    
    if user_id in encoding_cache:
        del encoding_cache[user_id]
    
    return {
        "success": True,
        "message": "Face encoding deleted"
    }


@router.get("/encodings")
def get_all_encodings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all face encodings for the desktop app cache."""
    reload_encoding_cache(db)
    
    result = []
    for user_id, encodings in encoding_cache.items():
        for enc in encodings:
            result.append({
                "user_id": str(user_id),
                "user_name": user_names.get(user_id, "Unknown"),
                "encoding": enc.tolist()
            })
    
    return {
        "success": True,
        "data": result,
        "count": len(result)
    }