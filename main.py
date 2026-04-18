import sys
import threading
from PyQt6.QtWidgets import QApplication
from ui.window import JarvisWindow

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = JarvisWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()