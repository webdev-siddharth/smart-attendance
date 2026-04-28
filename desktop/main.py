import sys
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    # Create and show window - MainWindow handles login internally
    window = MainWindow()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    # Run with python main.py 2> error.log to capture errors
    main()