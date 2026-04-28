import cv2
import face_recognition
import numpy as np
from typing import Optional, Tuple
from config import FACE_MATCH_THRESHOLD


class FaceService:
    def __init__(self):
        self.known_encodings = {}
        self.known_users = {}
        self.threshold = FACE_MATCH_THRESHOLD
        
    def load_encodings(self, encodings_data: list):
        """Load face encodings from server response."""
        self.known_encodings.clear()
        self.known_users.clear()
        
        for item in encodings_data:
            user_id = item.get("user_id")
            encoding_list = item.get("encoding")
            if user_id and encoding_list:
                encoding = np.array(encoding_list)
                self.known_encodings[user_id] = encoding
                
    def add_user(self, user_id: str, name: str, encoding: np.ndarray):
        """Add a user to the local cache."""
        self.known_encodings[user_id] = encoding
        self.known_users[user_id] = name
        
    def remove_user(self, user_id: str):
        """Remove a user from local cache."""
        if user_id in self.known_encodings:
            del self.known_encodings[user_id]
        if user_id in self.known_users:
            del self.known_users[user_id]
            
    def match(self, frame: np.ndarray) -> Optional[Tuple[str, float, str]]:
        """Match a face in the frame against known encodings."""
        if not self.known_encodings:
            return None
            
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        face_locations = face_recognition.face_locations(rgb_frame)
        
        if not face_locations:
            return None
            
        current_encodings = face_recognition.face_encodings(rgb_frame, face_locations)
        
        if not current_encodings:
            return None
            
        unknown_encoding = current_encodings[0]
        
        if not self.known_encodings:
            return None
            
        known_ids = list(self.known_encodings.keys())
        known_encoding_list = [self.known_encodings[uid] for uid in known_ids]
        
        distances = face_recognition.face_distance(known_encoding_list, unknown_encoding)
        
        min_distance_idx = np.argmin(distances)
        min_distance = distances[min_distance_idx]
        confidence = 1.0 - min_distance
        
        if min_distance <= self.threshold:
            matched_id = known_ids[min_distance_idx]
            matched_name = self.known_users.get(matched_id, "Unknown")
            return matched_id, float(confidence), matched_name
            
        return None
        
    def get_face_locations(self, frame: np.ndarray) -> list:
        """Get bounding boxes for all faces in frame."""
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return face_recognition.face_locations(rgb_frame)
        
    def encode_single(self, frame: np.ndarray) -> Optional[np.ndarray]:
        """Encode a single face from frame."""
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        locations = face_recognition.face_locations(rgb_frame)
        
        if not locations:
            return None
            
        encodings = face_recognition.face_encodings(rgb_frame, locations)
        
        if encodings:
            return encodings[0]
        return None
        
    def encode_multiple(self, frames: list) -> Optional[np.ndarray]:
        """Encode multiple frames and return average encoding."""
        encodings = []
        
        for frame in frames:
            encoding = self.encode_single(frame)
            if encoding is not None:
                encodings.append(encoding)
                
        if not encodings:
            return None
            
        return np.mean(encodings, axis=0)
        
    def has_encodings(self) -> bool:
        """Check if there are any known encodings loaded."""
        return len(self.known_encodings) > 0
        
    def get_encoding_count(self) -> int:
        """Get number of loaded encodings."""
        return len(self.known_encodings)
