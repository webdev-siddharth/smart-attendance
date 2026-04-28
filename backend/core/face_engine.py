import os
import pickle
import numpy as np
import face_recognition
import cv2
from typing import Optional


def encode_face(image: np.ndarray) -> Optional[np.ndarray]:
    """
    Detect face in image, return 128-d encoding or None if no face found.
    """
    if image is None:
        return None
    
    rgb_frame = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    face_locations = face_recognition.face_locations(rgb_frame)
    
    if not face_locations:
        return None
    
    encodings = face_recognition.face_encodings(rgb_frame, face_locations)
    
    if not encodings:
        return None
    
    return encodings[0]


def encode_face_from_path(path: str) -> Optional[np.ndarray]:
    """
    Load image from disk, return encoding.
    """
    if not os.path.exists(path):
        return None
    
    image = cv2.imread(path)
    if image is None:
        return None
    
    return encode_face(image)


def match_face(
    unknown_encoding: np.ndarray,
    known_encodings: list,
    threshold: float = 0.5
) -> tuple:
    """
    Compare unknown against known list. Return (index, confidence) or (None, 0.0).
    Higher confidence means better match.
    """
    if not known_encodings or unknown_encoding is None:
        return None, 0.0
    
    distances = face_recognition.face_distance(known_encodings, unknown_encoding)
    
    if len(distances) == 0:
        return None, 0.0
    
    min_distance_idx = np.argmin(distances)
    min_distance = distances[min_distance_idx]
    
    confidence = 1.0 - min_distance
    
    if confidence >= (1.0 - threshold):
        return min_distance_idx, float(confidence)
    
    return None, 0.0


def serialize_encoding(encoding: np.ndarray) -> bytes:
    """
    Serialize numpy array to bytes for DB storage.
    """
    return pickle.dumps(encoding)


def deserialize_encoding(data: bytes) -> np.ndarray:
    """
    Deserialize bytes back to numpy array.
    """
    return pickle.loads(data)