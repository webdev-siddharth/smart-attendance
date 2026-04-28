import cv2
import numpy as np
import time
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap, QPainter, QPen, QColor, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QPushButton, QMessageBox, QStackedWidget
)
from threads import CameraThread
from services import FaceService
from config import CAMERA_INDEX, AUTO_MARK_COOLDOWN_SECONDS


DARK_STYLE = """
QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
    font-family: 'Segoe UI', sans-serif;
}
QLabel {
    color: #cdd6f4;
}
QPushButton {
    background-color: #45475a;
    border: none;
    padding: 10px 20px;
    border-radius: 6px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #585b70;
}
QPushButton:disabled {
    background-color: #313244;
    color: #6c7086;
}
QPushButton#primary {
    background-color: #89b4fa;
    color: #1e1e2e;
}
QPushButton#primary:hover {
    background-color: #b4befe;
}
QPushButton#danger {
    background-color: #f38ba8;
    color: #1e1e2e;
}
QPushButton#danger:hover {
    background-color: #eba0ac;
}
QFrame#card {
    background-color: #313244;
    border-radius: 12px;
    padding: 20px;
}
"""


class CameraWidget(QWidget):
    attendance_marked = Signal(str, float)
    
    def __init__(self, face_service: FaceService, api_service, parent=None):
        super().__init__(parent)
        self.face_service = face_service
        self.api_service = api_service
        self.camera_thread = None
        self.current_match = None
        self.last_marked_times = {}
        self._frame_count = 0
        self._last_match_time = 0
        self._match_interval_ms = 1000
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        info_layout = QHBoxLayout()
        
        self.info_label = QLabel("Camera: Off")
        self.info_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        info_layout.addWidget(self.info_label)
        
        info_layout.addStretch()
        
        self.match_label = QLabel("")
        self.match_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #a6e3a1;")
        info_layout.addWidget(self.match_label)
        
        layout.addLayout(info_layout)
        
        self.video_label = QLabel()
        self.video_label.setMinimumSize(640, 480)
        self.video_label.setStyleSheet("background-color: #11111b; border-radius: 8px;")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setText("Camera Off")
        layout.addWidget(self.video_label)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        self.toggle_btn = QPushButton("Start Camera")
        self.toggle_btn.setObjectName("primary")
        self.toggle_btn.setMaximumWidth(200)
        self.toggle_btn.clicked.connect(self.toggle_camera)
        btn_layout.addWidget(self.toggle_btn)
        
        self.mark_btn = QPushButton("Mark Attendance")
        self.mark_btn.setObjectName("primary")
        self.mark_btn.setMaximumWidth(200)
        self.mark_btn.setEnabled(False)
        self.mark_btn.clicked.connect(self.mark_attendance)
        btn_layout.addWidget(self.mark_btn)
        
        layout.addLayout(btn_layout)
        
    def toggle_camera(self):
        if self.camera_thread and self.camera_thread.isRunning():
            self.stop_camera()
        else:
            self.start_camera()
            
    def start_camera(self):
        self.camera_thread = CameraThread(CAMERA_INDEX)
        self.camera_thread.frame_ready.connect(self.update_frame)
        self.camera_thread.error_occurred.connect(self.on_camera_error)
        self.camera_thread.start()
        self.toggle_btn.setText("Stop Camera")
        self.info_label.setText("Camera: On")
        
    def stop_camera(self):
        if self.camera_thread:
            thread = self.camera_thread
            self.camera_thread = None
            thread.stop()
        self.toggle_btn.setText("Start Camera")
        self.info_label.setText("Camera: Off")
        self.match_label.setText("")
        self.current_match = None
        self._last_match_time = 0
        self.video_label.setText("Camera Off")
        
    def update_frame(self, frame):
        if frame is None:
            return
        
        self._frame_count += 1
        
        # Show video immediately - no delay
        self.display_frame(frame)
        
        # Only run face matching every second (not every frame) to reduce lag
        current_time = int(time.time() * 1000)
        
        if current_time - self._last_match_time > self._match_interval_ms and self.face_service.has_encodings():
            self._last_match_time = current_time
            
            # Run matching in background
            result = self.face_service.match(frame)
            face_locations = self.face_service.get_face_locations(frame)
            
            display_frame = frame.copy()
            
            for location in face_locations:
                top, right, bottom, left = location
                color = (57, 179, 70) if result else (243, 139, 168)
                cv2.rectangle(display_frame, (left, top), (right, bottom), color, 2)
                
            if result:
                user_id, confidence, name = result
                self.current_match = result
                self.match_label.setText(f"Recognized: {name} ({confidence:.2%})")
                self.match_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #a6e3a1;")
                self.mark_btn.setEnabled(True)
                
                if self.check_cooldown(user_id):
                    self.mark_btn.setEnabled(False)
            else:
                self.current_match = None
                encoding_count = self.face_service.get_encoding_count()
                if face_locations:
                    self.match_label.setText(f"Unknown Face (Encs: {encoding_count})")
                    self.match_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #f38ba8;")
                else:
                    self.match_label.setText("Searching for face...")
                    self.match_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #cba6f7;")
                self.mark_btn.setEnabled(False)
            
            # Update display with rectangles
            self.display_frame(display_frame)
        
    def display_frame(self, frame):
        if frame is None:
            return
            
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_frame.shape
        bytes_per_line = ch * w
        qt_image = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
        
        # Get current size or use default
        label_width = self.video_label.width()
        label_height = self.video_label.height()
        
        if label_width <= 0:
            label_width = 640
        if label_height <= 0:
            label_height = 480
        
        scaled_image = qt_image.scaled(
            label_width, label_height,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.video_label.setPixmap(QPixmap.fromImage(scaled_image))
        
    def check_cooldown(self, user_id: str) -> bool:
        if user_id not in self.last_marked_times:
            return False
        elapsed = time.time() * 1000 - self.last_marked_times.get(user_id, 0)
        return elapsed < AUTO_MARK_COOLDOWN_SECONDS * 1000
        
    def mark_attendance(self):
        print("mark_attendance called")
        self.match_label.setText("Button clicked!")
        
        if not self.current_match:
            QMessageBox.warning(self, "Error", "No face recognized. Please wait for face detection.")
            return
            
        user_id, confidence, name = self.current_match
        print(f"Marking attendance for {user_id}, {name}, confidence: {confidence}")
        
        try:
            result = self.api_service.mark_attendance(user_id, confidence)
            print(f"API result: {result}")
        except Exception as e:
            print(f"Exception in mark_attendance: {e}")
            result = {"success": False, "error": str(e)}
        
        if result.get("success"):
            self.last_marked_times[user_id] = 0
            QMessageBox.information(
                self,
                "Success",
                f"Attendance marked for {name} (Confidence: {confidence:.2%})"
            )
        else:
            QMessageBox.warning(
                self,
                "Error",
                result.get("error", "Failed to mark attendance")
            )
            
    def on_camera_error(self, error_message):
        QMessageBox.critical(self, "Camera Error", error_message)
        self.stop_camera()
        
    def closeEvent(self, event):
        self.stop_camera()
        super().closeEvent(event)
