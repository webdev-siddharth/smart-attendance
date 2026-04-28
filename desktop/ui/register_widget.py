import cv2
import numpy as np
from io import BytesIO
from datetime import datetime
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QLineEdit, QComboBox,
    QMessageBox, QFrame, QScrollArea
)
from threads import CameraThread
from services import FaceService
from config import CAMERA_INDEX


class RegisterWidget(QWidget):
    user_registered = Signal(str, str)
    
    def __init__(self, api_service, face_service: FaceService):
        super().__init__()
        self.api_service = api_service
        self.face_service = face_service
        self.camera_thread = None
        self.captured_frames = []
        self.selected_role = "student"
        self.created_user_id = None
        self.init_ui()
        
    def init_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        
        form_label = QLabel("Register New User")
        form_label.setStyleSheet("font-size: 20px; font-weight: bold;")
        left_layout.addWidget(form_label)
        
        form_frame = QFrame()
        form_frame.setObjectName("card")
        form_frame.setStyleSheet("""
            QFrame#card {
                background-color: #313244;
                border-radius: 12px;
                padding: 20px;
            }
        """)
        form_layout = QVBoxLayout(form_frame)
        
        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("Name:"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter full name")
        name_layout.addWidget(self.name_input)
        form_layout.addLayout(name_layout)
        
        email_layout = QHBoxLayout()
        email_layout.addWidget(QLabel("Email:"))
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("Enter email address")
        email_layout.addWidget(self.email_input)
        form_layout.addLayout(email_layout)
        
        password_layout = QHBoxLayout()
        password_layout.addWidget(QLabel("Password:"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("Enter password")
        password_layout.addWidget(self.password_input)
        form_layout.addLayout(password_layout)
        
        role_layout = QHBoxLayout()
        role_layout.addWidget(QLabel("Role:"))
        self.role_combo = QComboBox()
        self.role_combo.addItems(["student", "staff", "admin"])
        role_layout.addWidget(self.role_combo)
        form_layout.addLayout(role_layout)
        
        left_layout.addWidget(form_frame)
        
        buttons_layout = QHBoxLayout()
        self.create_user_btn = QPushButton("Create User")
        self.create_user_btn.setObjectName("primary")
        self.create_user_btn.clicked.connect(self.create_user)
        buttons_layout.addWidget(self.create_user_btn)
        
        left_layout.addLayout(buttons_layout)
        
        left_layout.addStretch()
        
        main_layout.addWidget(left_panel, 1)
        
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        
        capture_label = QLabel("Face Capture")
        capture_label.setStyleSheet("font-size: 20px; font-weight: bold;")
        right_layout.addWidget(capture_label)
        
        self.camera_preview = QLabel("Camera Off")
        self.camera_preview.setMinimumSize(320, 240)
        self.camera_preview.setStyleSheet("""
            background-color: #11111b;
            border-radius: 8px;
            border: 2px solid #45475a;
        """)
        self.camera_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right_layout.addWidget(self.camera_preview)
        
        btn_layout = QHBoxLayout()
        self.camera_btn = QPushButton("Start Camera")
        self.camera_btn.setObjectName("primary")
        self.camera_btn.clicked.connect(self.toggle_camera)
        btn_layout.addWidget(self.camera_btn)
        
        self.capture_btn = QPushButton("Capture Frame")
        self.capture_btn.setEnabled(False)
        self.capture_btn.clicked.connect(self.capture_frame)
        btn_layout.addWidget(self.capture_btn)
        
        right_layout.addLayout(btn_layout)
        
        captured_label = QLabel("Captured Frames")
        captured_label.setStyleSheet("font-size: 14px; font-weight: bold; margin-top: 10px;")
        right_layout.addWidget(captured_label)
        
        self.captured_scroll = QScrollArea()
        self.captured_scroll.setWidgetResizable(True)
        self.captured_widget = QWidget()
        self.captured_layout = QHBoxLayout(self.captured_widget)
        self.captured_scroll.setWidget(self.captured_widget)
        self.captured_scroll.setMinimumHeight(100)
        right_layout.addWidget(self.captured_scroll)
        
        self.captured_count_label = QLabel("0/5 frames captured")
        right_layout.addWidget(self.captured_count_label)
        
        retake_btn = QPushButton("Retake All")
        retake_btn.clicked.connect(self.retake_frames)
        right_layout.addWidget(retake_btn)
        
        self.register_btn = QPushButton("Register Face")
        self.register_btn.setObjectName("primary")
        self.register_btn.setEnabled(False)
        self.register_btn.clicked.connect(self.register_face)
        right_layout.addWidget(self.register_btn)
        
        main_layout.addWidget(right_panel, 1)
        
    def toggle_camera(self):
        if self.camera_thread and self.camera_thread.isRunning():
            self.stop_camera()
        else:
            self.start_camera()
            
    def start_camera(self):
        self.camera_thread = CameraThread(CAMERA_INDEX)
        self.camera_thread.frame_ready.connect(self.update_preview)
        self.camera_thread.error_occurred.connect(self.on_camera_error)
        self.camera_thread.start()
        self.camera_btn.setText("Stop Camera")
        self.capture_btn.setEnabled(True)
        
    def stop_camera(self):
        if self.camera_thread:
            self.camera_thread.stop()
            self.camera_thread = None
        self.camera_btn.setText("Start Camera")
        self.capture_btn.setEnabled(False)
        self.camera_preview.setText("Camera Off")
        
    def update_preview(self, frame):
        if frame is None:
            return
            
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_frame.shape
        bytes_per_line = ch * w
        qt_image = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
        self.camera_preview.setPixmap(QPixmap.fromImage(qt_image))
        
    def on_camera_error(self, error_msg):
        QMessageBox.critical(self, "Camera Error", error_msg)
        self.stop_camera()
        
    def capture_frame(self):
        if not self.camera_thread:
            return
            
        ret, frame = self.camera_thread.capture.read()
        if not ret:
            QMessageBox.warning(self, "Error", "Failed to capture frame")
            return
            
        encoding = self.face_service.encode_single(frame)
        if encoding is None:
            QMessageBox.warning(self, "No Face Detected", "Please ensure your face is clearly visible in the camera")
            return
            
        self.captured_frames.append(frame)
        self.update_captured_preview()
        
        if len(self.captured_frames) >= 5:
            self.capture_btn.setEnabled(False)
            self.stop_camera()
            
        self.captured_count_label.setText(f"{len(self.captured_frames)}/5 frames captured")
        self.register_btn.setEnabled(len(self.captured_frames) >= 3)
        
    def update_captured_preview(self):
        while self.captured_layout.count():
            item = self.captured_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
                
        for i, frame in enumerate(self.captured_frames):
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w = rgb_frame.shape[:2]
            bytes_per_line = 3 * w
            qt_image = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
            label = QLabel()
            label.setPixmap(QPixmap.fromImage(qt_image).scaled(80, 60))
            label.setStyleSheet("border: 2px solid #a6e3a1; border-radius: 4px;")
            self.captured_layout.addWidget(label)
            
    def retake_frames(self):
        self.captured_frames = []
        self.update_captured_preview()
        self.captured_count_label.setText("0/5 frames captured")
        self.register_btn.setEnabled(False)
        if self.camera_thread and not self.camera_thread.isRunning():
            self.camera_btn.setText("Stop Camera")
            self.capture_btn.setEnabled(True)
            
    def create_user(self):
        name = self.name_input.text().strip()
        email = self.email_input.text().strip()
        password = self.password_input.text()
        role = self.role_combo.currentText()
        
        if not name or not email or not password:
            QMessageBox.warning(self, "Validation Error", "Please fill in all fields")
            return
            
        result = self.api_service.create_user(name, email, password, role)
        
        if result.get("success"):
            self.created_user_id = result.get("data", {}).get("id")
            self.user_registered.emit(self.created_user_id, name)
            QMessageBox.information(self, "Success", "User created successfully! Now capture face images.")
        else:
            QMessageBox.critical(self, "Error", result.get("error", "Failed to create user"))
            
    def register_face(self):
        if not self.captured_frames:
            QMessageBox.warning(self, "No Frames", "Please capture at least 3 frames")
            return
            
        if not self.created_user_id:
            QMessageBox.warning(self, "No User", "Please create a user first")
            return
            
        image_bytes_list = []
        for frame in self.captured_frames:
            _, buffer = cv2.imencode('.jpg', frame)
            image_bytes_list.append(buffer.tobytes())
            
        result = self.api_service.upload_multiple_face_encodings(self.created_user_id, image_bytes_list)
        
        if result.get("success"):
            QMessageBox.information(self, "Success", f"Face registered successfully! {result.get('count', 0)} encodings stored.")
            self.reset_form()
        else:
            QMessageBox.critical(self, "Error", result.get("error", "Failed to register face"))
            
    def reset_form(self):
        self.name_input.clear()
        self.email_input.clear()
        self.password_input.clear()
        self.role_combo.setCurrentIndex(0)
        self.captured_frames = []
        self.created_user_id = None
        self.update_captured_preview()
        self.captured_count_label.setText("0/5 frames captured")
        self.register_btn.setEnabled(False)
        
    def closeEvent(self, event):
        self.stop_camera()
        super().closeEvent(event)
