from datetime import date, datetime
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QComboBox, QDateEdit, QFileDialog,
    QMessageBox, QFrame
)
from services import ApiService


class ReportsWidget(QWidget):
    def __init__(self, api_service: ApiService):
        super().__init__()
        self.api_service = api_service
        self.selected_user_id = None
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        
        header_label = QLabel("Attendance Reports")
        header_label.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(header_label)
        
        filter_frame = QFrame()
        filter_frame.setObjectName("card")
        filter_frame.setStyleSheet("""
            QFrame#card {
                background-color: #313244;
                border-radius: 12px;
                padding: 15px;
            }
        """)
        filter_layout = QGridLayout(filter_frame)
        
        filter_layout.addWidget(QLabel("Start Date:"), 0, 0)
        self.start_date_edit = QDateEdit()
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setDate(date.today().replace(day=1))
        filter_layout.addWidget(self.start_date_edit, 0, 1)
        
        filter_layout.addWidget(QLabel("End Date:"), 0, 2)
        self.end_date_edit = QDateEdit()
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setDate(date.today())
        filter_layout.addWidget(self.end_date_edit, 0, 3)
        
        filter_layout.addWidget(QLabel("User:"), 1, 0)
        self.user_combo = QComboBox()
        self.user_combo.addItem("All Users", None)
        self.user_combo.currentIndexChanged.connect(self.on_user_changed)
        filter_layout.addWidget(self.user_combo, 1, 1)
        
        filter_layout.addWidget(QLabel("Status:"), 1, 2)
        self.status_combo = QComboBox()
        self.status_combo.addItems(["All", "present", "absent", "late"])
        filter_layout.addWidget(self.status_combo, 1, 3)
        
        filter_btn = QPushButton("Apply Filter")
        filter_btn.setObjectName("primary")
        filter_btn.clicked.connect(self.load_reports)
        filter_layout.addWidget(filter_btn, 0, 4, 2, 1)
        
        layout.addWidget(filter_frame)
        
        stats_layout = QHBoxLayout()
        
        self.total_label = QLabel("Total: 0")
        self.total_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        stats_layout.addWidget(self.total_label)
        
        self.present_stat = QLabel("Present: 0")
        self.present_stat.setStyleSheet("color: #a6e3a1; font-weight: bold;")
        stats_layout.addWidget(self.present_stat)
        
        self.absent_stat = QLabel("Absent: 0")
        self.absent_stat.setStyleSheet("color: #f38ba8; font-weight: bold;")
        stats_layout.addWidget(self.absent_stat)
        
        self.late_stat = QLabel("Late: 0")
        self.late_stat.setStyleSheet("color: #f9e2af; font-weight: bold;")
        stats_layout.addWidget(self.late_stat)
        
        stats_layout.addStretch()
        
        export_btn = QPushButton("Export CSV")
        export_btn.setObjectName("primary")
        export_btn.clicked.connect(self.export_csv)
        stats_layout.addWidget(export_btn)
        
        layout.addLayout(stats_layout)
        
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["Date", "Name", "Status", "Confidence", "Marked By", "Time"])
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
        layout.addWidget(self.table)
        
        self.load_users()
        
    def load_users(self):
        result = self.api_service.get_all_users()
        if result.get("success"):
            self.user_combo.clear()
            self.user_combo.addItem("All Users", None)
            for user in result.get("data", []):
                user_id = user.get("id")
                user_name = user.get("name")
                self.user_combo.addItem(user_name, user_id)
                
    def on_user_changed(self, index):
        self.selected_user_id = self.user_combo.currentData()
        
    def load_reports(self):
        start_date = self.start_date_edit.date().toPython()
        end_date = self.end_date_edit.date().toPython()
        status_filter = self.status_combo.currentText()
        if status_filter == "All":
            status_filter = None
            
        result = self.api_service.get_attendance(
            start_date=start_date,
            end_date=end_date,
            user_id=self.selected_user_id,
            status_filter=status_filter
        )
        
        if result.get("success"):
            records = result.get("data", [])
            self.update_table(records)
            self.update_stats(records)
        else:
            QMessageBox.warning(self, "Error", result.get("error", "Failed to load reports"))
            
    def update_table(self, records: list):
        self.table.setRowCount(len(records))
        
        for row, record in enumerate(records):
            date_str = record.get("session_date", "")
            if isinstance(date_str, str) and "T" in date_str:
                date_str = date_str.split("T")[0]
            self.table.setItem(row, 0, QTableWidgetItem(date_str))
            
            self.table.setItem(row, 1, QTableWidgetItem(record.get("user_name", "Unknown")))
            
            status = record.get("status", "")
            status_item = QTableWidgetItem(status)
            if status == "present":
                status_item.setBackground(Qt.GlobalColor.darkGreen)
            elif status == "absent":
                status_item.setBackground(Qt.GlobalColor.darkRed)
            else:
                status_item.setBackground(Qt.GlobalColor.darkYellow)
            self.table.setItem(row, 2, status_item)
            
            conf = record.get("confidence")
            conf_str = f"{conf:.2%}" if conf else "N/A"
            self.table.setItem(row, 3, QTableWidgetItem(conf_str))
            
            self.table.setItem(row, 4, QTableWidgetItem(record.get("marked_by", "")))
            
            timestamp = record.get("timestamp", "")
            if timestamp:
                time_str = timestamp.split("T")[1][:8] if "T" in timestamp else ""
            else:
                time_str = ""
            self.table.setItem(row, 5, QTableWidgetItem(time_str))
            
    def update_stats(self, records: list):
        total = len(records)
        present = sum(1 for r in records if r.get("status") == "present")
        absent = sum(1 for r in records if r.get("status") == "absent")
        late = sum(1 for r in records if r.get("status") == "late")
        
        self.total_label.setText(f"Total: {total}")
        self.present_stat.setText(f"Present: {present}")
        self.absent_stat.setText(f"Absent: {absent}")
        self.late_stat.setText(f"Late: {late}")
        
    def export_csv(self):
        start_date = self.start_date_edit.date().toPython()
        end_date = self.end_date_edit.date().toPython()
        
        result = self.api_service.export_csv(start_date, end_date)
        
        if result.get("success"):
            csv_content = result.get("data", "")
            filename = result.get("filename", f"attendance_{start_date}_{end_date}.csv")
            
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                "Save CSV",
                filename,
                "CSV Files (*.csv)"
            )
            
            if file_path:
                try:
                    with open(file_path, 'w') as f:
                        f.write(csv_content)
                    QMessageBox.information(self, "Success", f"CSV exported to {file_path}")
                except Exception as e:
                    QMessageBox.critical(self, "Error", f"Failed to save file: {str(e)}")
        else:
            QMessageBox.warning(self, "Error", result.get("error", "Failed to export CSV"))
