import cv2
import numpy as np
import time
from PySide6.QtCore import QThread, Signal


class CameraThread(QThread):
    frame_ready = Signal(object)
    error_occurred = Signal(str)
    
    def __init__(self, camera_index: int = 0):
        super().__init__()
        self.camera_index = camera_index
        self.running = False
        self.capture = None
        self.frame_delay = 1/30  # 30 FPS
        
    def run(self):
        self.running = True
        self.capture = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)  # DirectShow for Windows
        
        if not self.capture.isOpened():
            self.error_occurred.emit(f"Cannot open camera {self.camera_index}")
            return
        
        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.capture.set(cv2.CAP_PROP_FPS, 30)
        
        while self.running:
            ret, frame = self.capture.read()
            
            if ret and frame is not None:
                # Emit frame for display
                self.frame_ready.emit(frame)
            else:
                # Small delay on read failure
                time.sleep(0.1)
            
            # Limit to 30 FPS
            time.sleep(self.frame_delay)
            
        if self.capture:
            self.capture.release()
        
    def stop(self):
        self.running = False
        if self.capture is not None:
            try:
                self.capture.release()
            except:
                pass
        self.quit()
        self.wait(2000)  # Wait up to 2 seconds
        
    def is_running(self):
        return self.running