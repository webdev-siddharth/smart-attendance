import numpy as np
from PySide6.QtCore import QThread, Signal


class RecognitionThread(QThread):
    match_found = Signal(str, float, str)
    no_match = Signal()
    faces_detected = Signal(list)
    encoding_complete = Signal(object, list)
    
    def __init__(self, face_service):
        super().__init__()
        self.face_service = face_service
        self.pending_frame = None
        self.running = False
        
    def run(self):
        self.running = True
        while self.running:
            if self.pending_frame is not None:
                frame = self.pending_frame
                self.pending_frame = None
                self._process_frame(frame)
                
    def process_frame(self, frame):
        if not self.running:
            self.running = True
            self.start()
        self.pending_frame = frame
        
    def _process_frame(self, frame):
        if frame is None:
            return
            
        result = self.face_service.match(frame)
        
        if result:
            user_id, confidence, name = result
            self.match_found.emit(user_id, confidence, name)
        else:
            self.no_match.emit()
            
    def encode_frame(self, frame):
        encoding = self.face_service.encode_single(frame)
        if encoding is not None:
            face_locations = self.face_service.get_face_locations(frame)
            self.encoding_complete.emit(encoding, face_locations)
        else:
            self.encoding_complete.emit(None, [])
            
    def stop(self):
        self.running = False
        self.quit()
        self.wait()
