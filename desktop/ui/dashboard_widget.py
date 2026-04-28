import cv2
import numpy as np
from datetime import date
from io import BytesIO
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap, QImage
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QFrame, QMessageBox, QDialog, QLineEdit,
    QComboBox, QDateEdit
)
from services import ApiService
from config import API_BASE_URL


class DashboardWidget(QWidget):
    def __init__(self, api_service: ApiService, camera_widget=None):
        super().__init__()
        self.api_service = api_service
        self.camera_widget = camera_widget
        self.init_ui()
        self.setup_timer()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        
        header_layout = QHBoxLayout()
        title = QLabel("Today's Attendance")
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: #cdd6f4;")
        header_layout.addWidget(title)
        header_layout.addStretch()
        
        self.date_label = QLabel(date.today().strftime("%B %d, %Y"))
        self.date_label.setStyleSheet("font-size: 18px; color: #a6adc8;")
        header_layout.addWidget(self.date_label)
        
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh_data)
        header_layout.addWidget(refresh_btn)
        
        layout.addLayout(header_layout)
        
        stats_layout = QGridLayout()
        stats_layout.setSpacing(15)
        
        self.present_card, self.present_value_label = self.create_stat_card("Present", "0", "#a6e3a1")
        self.absent_card, self.absent_value_label = self.create_stat_card("Absent", "0", "#f38ba8")
        self.late_card, self.late_value_label = self.create_stat_card("Late", "0", "#f9e2af")
        self.total_card, self.total_value_label = self.create_stat_card("Total Users", "0", "#89b4fa")
        
        stats_layout.addWidget(self.present_card, 0, 0)
        stats_layout.addWidget(self.absent_card, 0, 1)
        stats_layout.addWidget(self.late_card, 0, 2)
        stats_layout.addWidget(self.total_card, 0, 3)
        
        layout.addLayout(stats_layout)
        
        camera_label = QLabel("Live Camera Feed")
        camera_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(camera_label)
        
        if self.camera_widget:
            layout.addWidget(self.camera_widget, stretch=1)
        else:
            camera_placeholder = QLabel("Camera not available")
            camera_placeholder.setMinimumHeight(300)
            camera_placeholder.setStyleSheet("background-color: #1e1e2e; border-radius: 8px;")
            camera_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(camera_placeholder, stretch=1)
            
        table_label = QLabel("Recent Attendance Records")
        table_label.setStyleSheet("font-size: 16px; font-weight: bold; margin-top: 15px;")
        layout.addWidget(table_label)
        
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Name", "Time", "Status", "Confidence", "Marked By"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #1e1e2e;
                border: none;
                border-radius: 8px;
            }
            QTableWidget::item {
                padding: 8px;
            }
            QHeaderView::section {
                background-color: #313244;
                padding: 8px;
                border: none;
                font-weight: bold;
            }
        """)
        layout.addWidget(self.table, stretch=2)
        
    def create_stat_card(self, title: str, value: str, color: str) -> tuple:
        card = QFrame()
        card.setObjectName("card")
        card.setStyleSheet(f"""
            QFrame#card {{
                background-color: #313244;
                border-radius: 12px;
                border-left: 4px solid {color};
            }}
        """)
        card.setMinimumHeight(100)
        
        layout = QVBoxLayout(card)
        layout.setContentsMargins(15, 15, 15, 15)
        
        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 14px; color: #a6adc8;")
        layout.addWidget(title_label)
        
        value_label = QLabel(value)
        value_label.setStyleSheet(f"font-size: 32px; font-weight: bold; color: {color};")
        layout.addWidget(value_label)
        
        return card, value_label
        
    def setup_timer(self):
        self.timer = QTimer()
        self.timer.timeout.connect(self.refresh_data)
        self.timer.setInterval(30000)
        
    def refresh_data(self):
        summary = self.api_service.get_summary()
        if summary.get("success"):
            data = summary.get("data", {})
            if hasattr(self, 'present_value_label'):
                self.present_value_label.setText(str(data.get("present", 0)))
            if hasattr(self, 'absent_value_label'):
                self.absent_value_label.setText(str(data.get("absent", 0)))
            if hasattr(self, 'late_value_label'):
                self.late_value_label.setText(str(data.get("late", 0)))
            if hasattr(self, 'total_value_label'):
                self.total_value_label.setText(str(data.get("total_users", 0)))
        
        attendance = self.api_service.get_today_attendance()
        if attendance.get("success"):
            records = attendance.get("data", [])
            self.update_table(records)
            
    def update_table(self, records: list):
        self.table.setRowCount(len(records))
        
        for row, record in enumerate(records):
            self.table.setItem(row, 0, QTableWidgetItem(record.get("user_name", "Unknown")))
            
            timestamp = record.get("timestamp", "")
            if timestamp:
                time_str = timestamp.split("T")[1][:8]
            else:
                time_str = ""
            self.table.setItem(row, 1, QTableWidgetItem(time_str))
            
            status_item = QTableWidgetItem(record.get("status", ""))
            if record.get("status") == "present":
                status_item.setBackground(Qt.GlobalColor.darkGreen)
            elif record.get("status") == "absent":
                status_item.setBackground(Qt.GlobalColor.darkRed)
            else:
                status_item.setBackground(Qt.GlobalColor.darkYellow)
            self.table.setItem(row, 2, status_item)
            
            conf = record.get("confidence")
            conf_str = f"{conf:.2%}" if conf else "N/A"
            self.table.setItem(row, 3, QTableWidgetItem(conf_str))
            
            self.table.setItem(row, 4, QTableWidgetItem(record.get("marked_by", "")))
            
            for i in range(5):
                self.table.item(row, i).setTextAlignment(Qt.AlignmentFlag.AlignCenter)
