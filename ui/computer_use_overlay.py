from PyQt6.QtWidgets import QWidget, QPushButton, QVBoxLayout
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QRect
from PyQt6.QtGui import QFont, QPainter, QColor, QPen
import math


class ComputerUseOverlay(QWidget):
    stop_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFixedSize(110, 110)
        self._angle = 0

        # Timer runs only animation — lightweight
        self._timer = QTimer(self)
        self._timer.setInterval(40)   # 25fps is enough for spinner
        self._timer.timeout.connect(self._tick)

        self.stop_btn = QPushButton("■\nSTOP", self)
        self.stop_btn.setGeometry(20, 20, 70, 70)
        self.stop_btn.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        self.stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stop_btn.clicked.connect(self.stop_requested.emit)
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background: rgba(4,12,24,210);
                color: #ff4444;
                border: 2px solid #ff4444;
                border-radius: 35px;
            }
            QPushButton:hover {
                background: rgba(42,10,10,230);
            }
        """)

    def show_overlay(self):
        from PyQt6.QtWidgets import QApplication
        screen = QApplication.primaryScreen().geometry()
        self.move(
            screen.width() // 2 - 55,
            screen.height() - 170
        )
        self.show()
        self.raise_()
        self._timer.start()

    def hide_overlay(self):
        self._timer.stop()
        self.hide()

    def set_step(self, text):
        self.stop_btn.setText(f"■\nSTOP")
        self.update()

    def _tick(self):
        self._angle = (self._angle + 6) % 360
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy, r = 55, 55, 48

        # Dim ring
        p.setPen(QPen(QColor(0, 212, 255, 40), 3))
        p.drawEllipse(cx - r, cy - r, r * 2, r * 2)

        # Spinning arc
        p.setPen(QPen(QColor(0, 212, 255, 255), 3))
        p.drawArc(QRect(cx-r, cy-r, r*2, r*2),
                  self._angle * 16, 100 * 16)

        p.end()