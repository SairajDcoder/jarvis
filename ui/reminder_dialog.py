from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QFrame, QScrollArea,
    QWidget, QTimeEdit, QDateEdit
)
from PyQt6.QtCore import Qt, QTime, QDate, pyqtSignal
from PyQt6.QtGui import QFont
from datetime import datetime


class ReminderDialog(QDialog):
    reminder_added = pyqtSignal(str, object)   # message, datetime

    def __init__(self, reminders, parent=None):
        super().__init__(parent)
        self.setWindowTitle("J.A.R.V.I.S  —  Reminders")
        self.setFixedSize(460, 520)
        self.setModal(True)
        self.reminders = reminders
        self.setStyleSheet(self._stylesheet())
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Title
        title_bar = QFrame()
        title_bar.setObjectName("titleBar")
        title_bar.setFixedHeight(52)
        tb = QHBoxLayout(title_bar)
        tb.setContentsMargins(20, 0, 20, 0)
        icon = QLabel("⏰")
        icon.setFont(QFont("Segoe UI", 20))
        t = QLabel("REMINDERS")
        t.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        t.setStyleSheet("color:#00d4ff; letter-spacing:3px;")
        tb.addWidget(icon)
        tb.addSpacing(10)
        tb.addWidget(t)
        tb.addStretch()
        root.addWidget(title_bar)

        body = QWidget()
        body.setStyleSheet("background:#040c18;")
        bv = QVBoxLayout(body)
        bv.setContentsMargins(20, 16, 20, 16)
        bv.setSpacing(12)

        # ── Add new reminder ──
        section = QLabel("NEW REMINDER")
        section.setStyleSheet("color:#00d4ff; font-family:Consolas; font-size:10px; font-weight:bold; letter-spacing:2px;")
        bv.addWidget(section)

        self.msg_input = QLineEdit()
        self.msg_input.setObjectName("inputField")
        self.msg_input.setPlaceholderText("  Reminder message...")
        self.msg_input.setFixedHeight(36)
        bv.addWidget(self.msg_input)

        # Date + Time row
        dt_row = QHBoxLayout()
        dt_row.setSpacing(10)

        self.date_input = QDateEdit()
        self.date_input.setObjectName("inputField")
        self.date_input.setFixedHeight(36)
        self.date_input.setDate(QDate.currentDate())
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("dd/MM/yyyy")
        dt_row.addWidget(self.date_input)

        self.time_input = QTimeEdit()
        self.time_input.setObjectName("inputField")
        self.time_input.setFixedHeight(36)
        self.time_input.setTime(QTime.currentTime().addSecs(300))
        self.time_input.setDisplayFormat("hh:mm AP")
        dt_row.addWidget(self.time_input)

        bv.addLayout(dt_row)

        add_btn = QPushButton("+ Add Reminder")
        add_btn.setObjectName("addBtn")
        add_btn.setFixedHeight(36)
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.clicked.connect(self._add_reminder)
        bv.addWidget(add_btn)

        # ── Existing reminders ──
        section2 = QLabel("UPCOMING REMINDERS")
        section2.setStyleSheet("color:#00d4ff; font-family:Consolas; font-size:10px; font-weight:bold; letter-spacing:2px; margin-top:8px;")
        bv.addWidget(section2)

        # Scroll area for reminder list
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background:#040c18; border:none;")
        scroll.setFixedHeight(200)

        self.list_widget = QWidget()
        self.list_layout = QVBoxLayout(self.list_widget)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(6)
        self.list_layout.addStretch()

        scroll.setWidget(self.list_widget)
        bv.addWidget(scroll)

        self._refresh_list()

        root.addWidget(body, stretch=1)

        # Close button
        btn_frame = QFrame()
        btn_frame.setObjectName("btnFrame")
        btn_frame.setFixedHeight(52)
        bh = QHBoxLayout(btn_frame)
        bh.setContentsMargins(20, 8, 20, 8)
        bh.addStretch()
        close_btn = QPushButton("Close")
        close_btn.setObjectName("cancelBtn")
        close_btn.setFixedHeight(36)
        close_btn.setMinimumWidth(100)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        bh.addWidget(close_btn)
        root.addWidget(btn_frame)

    def _add_reminder(self):
        msg = self.msg_input.text().strip()
        if not msg:
            return
        d = self.date_input.date()
        t = self.time_input.time()
        due = datetime(d.year(), d.month(), d.day(), t.hour(), t.minute())
        if due <= datetime.now():
            self.msg_input.setPlaceholderText("  ⚠ Please set a future time!")
            return
        self.msg_input.clear()
        self.reminder_added.emit(msg, due)
        self.reminders = self.reminders   # will be updated by parent
        self._refresh_list()

    def update_reminders(self, reminders):
        self.reminders = reminders
        self._refresh_list()

    def _refresh_list(self):
        # Clear existing items
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self.reminders:
            empty = QLabel("No upcoming reminders.")
            empty.setStyleSheet("color:#1a4a6a; font-family:Consolas; font-size:10px;")
            self.list_layout.insertWidget(0, empty)
            return

        for i, r in enumerate(self.reminders):
            due = datetime.fromisoformat(r["due"])
            card = QFrame()
            card.setObjectName("reminderCard")
            ch = QHBoxLayout(card)
            ch.setContentsMargins(10, 6, 10, 6)

            info = QVBoxLayout()
            msg_lbl = QLabel(r["message"])
            msg_lbl.setStyleSheet("color:#c8e8ff; font-family:'Segoe UI'; font-size:11px;")
            due_lbl = QLabel(due.strftime(">> %d %b %Y  at  %I:%M %p"))
            due_lbl.setStyleSheet("color:#3a7abd; font-family:Consolas; font-size:9px;")
            info.addWidget(msg_lbl)
            info.addWidget(due_lbl)
            ch.addLayout(info, stretch=1)

            del_btn = QPushButton("✕")
            del_btn.setObjectName("delBtn")
            del_btn.setFixedSize(26, 26)
            del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            del_btn.clicked.connect(lambda checked, idx=i: self._delete(idx))
            ch.addWidget(del_btn)

            self.list_layout.insertWidget(self.list_layout.count() - 1, card)

    def _delete(self, idx):
        self.reminders.pop(idx)
        self._refresh_list()

    def _stylesheet(self):
        return """
        QDialog  { background:#040c18; }
        #titleBar {
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #040c18, stop:0.5 #071525, stop:1 #040c18);
            border-bottom: 2px solid #00d4ff;
        }
        #titleBar QLabel { color:#00d4ff; }
        #inputField {
            background:#071525; color:#ffffff;
            border:1px solid #0a3060; border-radius:6px;
            padding:0 10px;
            font-family:'Segoe UI'; font-size:11px;
        }
        #inputField:focus { border:1px solid #00d4ff; }
        QDateEdit, QTimeEdit {
            background:#071525; color:#00d4ff;
            border:1px solid #0a3060; border-radius:6px;
            padding:0 8px;
            font-family:Consolas; font-size:11px;
        }
        QDateEdit::drop-down, QTimeEdit::drop-down { border:none; }
        #addBtn {
            background:#0a3a6a; color:#00d4ff;
            border:1px solid #00d4ff; border-radius:6px;
            font-family:'Segoe UI'; font-size:11px; font-weight:bold;
        }
        #addBtn:hover { background:#0a5a9a; }
        #reminderCard {
            background:#071525;
            border:1px solid #0a2540;
            border-radius:6px;
        }
        #delBtn {
            background:transparent; color:#ff5555;
            border:1px solid #ff5555; border-radius:13px;
            font-size:10px;
        }
        #delBtn:hover { background:#2a0a0a; }
        #btnFrame { background:#030a14; border-top:1px solid #0a2540; }
        #cancelBtn {
            background:transparent; color:#3a7abd;
            border:1px solid #0a2540; border-radius:6px;
            font-family:'Segoe UI'; font-size:11px;
        }
        #cancelBtn:hover { color:#ffffff; border-color:#3a7abd; }
        """