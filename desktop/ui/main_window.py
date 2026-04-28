import sys
import os
import json
from datetime import datetime, timedelta
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QMessageBox,
    QLineEdit, QFrame, QGraphicsDropShadowEffect
)
from PySide6.QtGui import QIcon, QFont
from services import ApiService, FaceService
from ui.dashboard_widget import DashboardWidget
from ui.camera_widget import CameraWidget
from ui.register_widget import RegisterWidget
from ui.reports_widget import ReportsWidget

TOKEN_FILE = "session.dat"
LOGIN_DAYS = 3


DARK_STYLESHEET = """
QMainWindow {
    background-color: #1e1e2e;
}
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
    padding: 12px 24px;
    border-radius: 8px;
    font-weight: bold;
    font-size: 14px;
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
QPushButton#sidebar {
    background-color: transparent;
    text-align: left;
    padding: 15px 20px;
    border-radius: 0;
    font-size: 14px;
}
QPushButton#sidebar:hover {
    background-color: #313244;
}
QPushButton#sidebar.active {
    background-color: #313244;
    border-left: 3px solid #89b4fa;
}
QLineEdit {
    background-color: #313244;
    border: 2px solid #45475a;
    border-radius: 8px;
    padding: 10px 15px;
    color: #cdd6f4;
    font-size: 14px;
}
QLineEdit:focus {
    border-color: #89b4fa;
}
QLineEdit::placeholder {
    color: #6c7086;
}
QFrame#sidebar {
    background-color: #181825;
}
QFrame#header {
    background-color: #181825;
    border-bottom: 1px solid #313244;
}
QFrame#card {
    background-color: #313244;
    border-radius: 12px;
}
"""


def save_session(token: str, user_info: dict):
    session_data = {
        "token": token,
        "user_info": user_info,
        "expires": (datetime.now() + timedelta(days=LOGIN_DAYS)).isoformat()
    }
    with open(TOKEN_FILE, "w") as f:
        json.dump(session_data, f)


def load_session() -> tuple:
    if not os.path.exists(TOKEN_FILE):
        return None, None
    
    try:
        with open(TOKEN_FILE, "r") as f:
            session_data = json.load(f)
        
        expires = datetime.fromisoformat(session_data["expires"])
        if expires < datetime.now():
            os.remove(TOKEN_FILE)
            return None, None
        
        return session_data.get("token"), session_data.get("user_info")
    except:
        return None, None


class LoginDialog(QWidget):
    login_success = None
    
    def __init__(self, api_service: ApiService):
        super().__init__()
        self.api_service = api_service
        self.init_ui()
        
    def init_ui(self):
        self.setWindowTitle("Face Attendance - Login")
        self.setFixedSize(400, 400)
        self.setStyleSheet(DARK_STYLESHEET)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        title = QLabel("Face Attendance System")
        title.setStyleSheet("font-size: 24px; font-weight: bold; margin-bottom: 10px;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        subtitle = QLabel("Sign in to continue")
        subtitle.setStyleSheet("color: #6c7086; margin-bottom: 30px;")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)
        
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("Email")
        self.email_input.returnPressed.connect(self.do_login)
        layout.addWidget(self.email_input)
        
        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Password")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.returnPressed.connect(self.do_login)
        layout.addWidget(self.password_input)
        
        self.login_btn = QPushButton("Sign In")
        self.login_btn.setObjectName("primary")
        self.login_btn.clicked.connect(self.do_login)
        layout.addWidget(self.login_btn)
        
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #f38ba8;")
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.error_label)
        
        layout.addStretch()
        
    def do_login(self):
        email = self.email_input.text().strip()
        password = self.password_input.text()
        
        if not email or not password:
            self.error_label.setText("Please enter email and password")
            return
        
        result = self.api_service.login(email, password)
        
        if result.get("success"):
            self.login_success = True
            self.close()
        else:
            self.error_label.setText(result.get("error", "Login failed"))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.api_service = ApiService()
        self.face_service = FaceService()
        self.init_ui()
        
        # Try to restore session
        token, user_info = load_session()
        if token and user_info:
            self.api_service.set_token(token)
            self.api_service.user_info = user_info
            self.on_session_restored()
        else:
            # Show login first, then show main window
            self.show()
            self.show_login()
        
    def init_ui(self):
        self.setWindowTitle("Face Attendance System")
        self.setMinimumSize(1200, 800)
        self.setStyleSheet(DARK_STYLESHEET)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Create all UI elements first
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(250)
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)
        
        logo_label = QLabel("Face Attendance")
        logo_label.setStyleSheet("""
            font-size: 20px;
            font-weight: bold;
            padding: 20px;
            color: #89b4fa;
        """)
        sidebar_layout.addWidget(logo_label)
        
        self.nav_buttons = {}
        nav_items = [
            ("Dashboard", "dashboard"),
            ("Register User", "register"),
            ("Reports", "reports"),
        ]
        
        for label, key in nav_items:
            btn = QPushButton(label)
            btn.setObjectName("sidebar")
            btn.clicked.connect(lambda checked, k=key: self.switch_page(k))
            sidebar_layout.addWidget(btn)
            self.nav_buttons[key] = btn
            self.nav_buttons[key + "_btn"] = btn  # store reference
        
        # Store role for access control
        self.user_role = None
            
        sidebar_layout.addStretch()
        
        self.user_label = QLabel()
        self.user_label.setStyleSheet("padding: 15px 20px; color: #6c7086;")
        sidebar_layout.addWidget(self.user_label)
        
        logout_btn = QPushButton("Logout")
        logout_btn.setObjectName("danger")
        logout_btn.clicked.connect(self.logout)
        sidebar_layout.addWidget(logout_btn)
        
        main_layout.addWidget(self.sidebar)
        
        self.content_stack = QStackedWidget()
        main_layout.addWidget(self.content_stack, 1)
        
        self.camera_widget = CameraWidget(self.face_service, self.api_service)
        self.dashboard_widget = DashboardWidget(self.api_service, self.camera_widget)
        self.register_widget = RegisterWidget(self.api_service, self.face_service)
        self.reports_widget = ReportsWidget(self.api_service)
        
        self.content_stack.addWidget(self.dashboard_widget)
        self.content_stack.addWidget(self.register_widget)
        self.content_stack.addWidget(self.reports_widget)
        
        self.nav_buttons["dashboard"].setProperty("active", True)
        self.nav_buttons["dashboard"].style().unpolish(self.nav_buttons["dashboard"])
        self.nav_buttons["dashboard"].style().polish(self.nav_buttons["dashboard"])
        
    def on_session_restored(self):
        self.show()
        self.user_role = self.api_service.user_info.get("role", "student") if self.api_service.user_info else "student"
        
        # Hide register button for non-admins
        if self.user_role != "admin":
            self.nav_buttons["register"].hide()
        
        self.switch_page("dashboard")
        self.load_face_encodings()
        
    def show_login(self):
        self.login_dialog = LoginDialog(self.api_service)
        self.login_dialog.login_success = None
        self.login_dialog.show()
        self.login_dialog.email_input.setFocus()
        
        import time
        try:
            while self.login_dialog.login_success is None:
                from PySide6.QtWidgets import QApplication
                QApplication.processEvents()
                time.sleep(0.05)
                
                if not self.login_dialog.isVisible() and self.login_dialog.login_success is None:
                    break
            
            if self.login_dialog.login_success:
                self.on_login_success()
            else:
                QMessageBox.critical(self, "Error", "Login cancelled")
                sys.exit()
        except Exception as e:
            print(f"Error in show_login: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Error", f"Login error: {e}")
            sys.exit()
            
    def on_login_success(self):
        try:
            # Save session
            save_session(self.api_service.token, self.api_service.user_info or {})
            
            # Set user role for access control
            self.user_role = self.api_service.user_info.get("role", "student") if self.api_service.user_info else "student"
            
            # Hide Register User for non-admins
            if self.user_role != "admin" and "register" in self.nav_buttons:
                self.nav_buttons["register"].hide()
            
            self.login_dialog.close()
            self.user_label.setText(f"Logged in as: {self.api_service.user_info.get('name', 'User')}")
            self.show()
            self.load_face_encodings()
            
            # Start dashboard refresh after login
            self.dashboard_widget.refresh_data()
            self.dashboard_widget.timer.start()
            
            # Load reports
            self.reports_widget.load_reports()
        except Exception as e:
            print(f"Error in on_login_success: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Error", f"Error after login: {e}")
        
    def load_face_encodings(self):
        from config import API_BASE_URL
        import numpy as np
        try:
            import httpx
            # Get encodings from new endpoint
            response = httpx.get(
                f"{API_BASE_URL}/users/encodings",
                headers={"Authorization": f"Bearer {self.api_service.token}"}
            )
            
            if response.status_code == 200:
                data = response.json()
                encodings_data = data.get("data", [])
                
                for item in encodings_data:
                    user_id = item.get("user_id")
                    user_name = item.get("user_name", "Unknown")
                    encoding_list = item.get("encoding", [])
                    
                    if user_id and encoding_list:
                        encoding = np.array(encoding_list)
                        self.face_service.add_user(user_id, user_name, encoding)
                
                print(f"Loaded {len(encodings_data)} face encodings")
            else:
                # Fallback: just load names
                response = httpx.get(
                    f"{API_BASE_URL}/users/",
                    headers={"Authorization": f"Bearer {self.api_service.token}"}
                )
                if response.status_code == 200:
                    users_data = response.json().get("data", [])
                    for user in users_data:
                        self.face_service.known_users[user["id"]] = user["name"]
                        
        except Exception as e:
            print(f"Failed to load encodings: {e}")
            
    def switch_page(self, key: str):
        for btn_key, btn in self.nav_buttons.items():
            btn.setProperty("active", btn_key == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            
        if key == "dashboard":
            self.content_stack.setCurrentWidget(self.dashboard_widget)
        elif key == "register":
            self.content_stack.setCurrentWidget(self.register_widget)
        elif key == "reports":
            self.content_stack.setCurrentWidget(self.reports_widget)
            
    def logout(self):
        reply = QMessageBox.question(
            self, "Logout", "Are you sure you want to logout?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            # Clear session
            if os.path.exists(TOKEN_FILE):
                os.remove(TOKEN_FILE)
            
            self.api_service.clear_token()
            self.hide()
            self.show_login()
