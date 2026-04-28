import sys
import re
import os
from core.wakeword import WakeWordDetector
from skills.gestures import GestureController
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLineEdit, QPushButton, QLabel, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject, QThread, pyqtSlot
from PyQt6.QtGui import QFont, QTextCursor, QColor

from core.assistant import Assistant
from core.voice import Voice
from core.computer import Computer
import threading
from core.sysmon import SystemMonitor
from ui.settings import SettingsDialog, load_settings
from core.notifications import NotificationSystem
from ui.reminder_dialog import ReminderDialog
from core.computer_use import ComputerUse
from ui.computer_use_overlay import ComputerUseOverlay

# Fix DPI warning on Windows
try:
    from ctypes import windll
    windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass


# ── Signals ─────────────────────────────────────────────────────────────────
class Signals(QObject):
    response_ready   = pyqtSignal(str)
    user_message     = pyqtSignal(str)
    status_change    = pyqtSignal(str)
    listening_start  = pyqtSignal()
    listening_stop   = pyqtSignal()
    gesture_message  = pyqtSignal(str)        # ← ADD THIS
    screenshot_modal = pyqtSignal()           # ← ADD THIS
    cu_started = pyqtSignal()
    cu_stopped = pyqtSignal()
    cu_step    = pyqtSignal(str)


# ── AI Worker ────────────────────────────────────────────────────────────────
class AssistantWorker(QThread):
    def __init__(self, assistant, computer, voice, text, signals):
        super().__init__()
        self.assistant = assistant
        self.computer  = computer
        self.voice     = voice
        self.text      = text
        self.signals   = signals

    def run(self):
        self.signals.status_change.emit("PROCESSING")
        # Check if this is a computer use task
        cu_keywords = [
            "open chrome", "search for", "download", "click on",
            "go to", "browse", "find on screen", "solve the quiz",
            "fill the form", "scroll down on", "type in"
        ]
        text_lower = self.text.lower()
        is_cu_task = any(kw in text_lower for kw in cu_keywords)

        if is_cu_task:
            self.signals.response_ready.emit(
                "Switching to computer control mode, sir. Stand by."
            )
            self.signals.status_change.emit("ONLINE")
            # Trigger computer use from outside
            self.signals.user_message.emit(f"__CU__:{self.text}")
            return

        reply = self.assistant.chat(self.text)
        self.computer.execute(reply)
        self.signals.response_ready.emit(reply)
        self.signals.status_change.emit("ONLINE")
        self.voice.speak(reply)


# ── Voice Worker ─────────────────────────────────────────────────────────────
class VoiceWorker(QThread):
    def __init__(self, voice, signals):
        super().__init__()
        self.voice   = voice
        self.signals = signals
        self.running = True

    def run(self):
        while self.running:
            self.signals.listening_start.emit()
            self.signals.status_change.emit("LISTENING")
            text = self.voice.listen()
            self.signals.listening_stop.emit()
            if text:
                self.signals.user_message.emit(text)
                break

    def stop(self):
        self.running = False

from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel

class ScreenshotModal(QDialog):
    def __init__(self, parent=None, gesture_controller=None):
        super().__init__(parent)
        self.gesture_controller = gesture_controller
        self.setWindowTitle("JARVIS — Confirm Screenshot")
        self.setFixedSize(380, 200)
        self.setModal(True)
        # Always on top of all windows
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setStyleSheet("""
            QDialog {
                background-color: #040c18;
                border: 2px solid #00d4ff;
                border-radius: 10px;
            }
            QLabel {
                color: #00d4ff;
                font-family: 'Segoe UI';
                font-size: 14px;
            }
            QPushButton {
                font-family: 'Segoe UI';
                font-size: 12px;
                font-weight: bold;
                border-radius: 6px;
                padding: 8px 24px;
            }
            #acceptBtn {
                background: #0a3a6a;
                color: #00d4ff;
                border: 1px solid #00d4ff;
            }
            #acceptBtn:hover { background: #0a5a9a; }
            #rejectBtn {
                background: #2a0a0a;
                color: #ff5555;
                border: 1px solid #ff5555;
            }
            #rejectBtn:hover { background: #4a0a0a; }
        """)

        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 20)
        v.setSpacing(16)

        icon_lbl = QLabel("📸  Screenshot Detected")
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setFont(QFont("Segoe UI", 15, QFont.Weight.Bold))
        v.addWidget(icon_lbl)

        sub = QLabel("Swag gesture confirmed. Take screenshot?\n(You can also show 👍 thumbs up to confirm)")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet("color: #7ab8ff; font-size: 11px;")
        v.addWidget(sub)

        btns = QHBoxLayout()
        btns.setSpacing(12)

        accept = QPushButton("✓  CONFIRM")
        accept.setObjectName("acceptBtn")
        accept.setCursor(Qt.CursorShape.PointingHandCursor)
        accept.clicked.connect(self.accept)
        btns.addWidget(accept)

        reject = QPushButton("✕  CANCEL")
        reject.setObjectName("rejectBtn")
        reject.setCursor(Qt.CursorShape.PointingHandCursor)
        reject.clicked.connect(self.reject)
        btns.addWidget(reject)

        v.addLayout(btns)

        # Poll for thumbs-up gesture to auto-accept
        self._gesture_timer = QTimer(self)
        self._gesture_timer.timeout.connect(self._check_thumbs_up)
        self._gesture_timer.start(200)  # check every 200ms

    def _check_thumbs_up(self):
        if self.gesture_controller and getattr(self.gesture_controller, 'thumbs_up_confirm', False):
            self.gesture_controller.thumbs_up_confirm = False
            self.accept()

# ── Main Window ──────────────────────────────────────────────────────────────
class JarvisWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.assistant    = Assistant()
        self.voice        = Voice()
        self.computer     = Computer()
        self.signals      = Signals()
        self.is_listening = False
        self.voice_worker = None
        self.worker       = None
        self.gesture_controller = GestureController(
            on_gesture_callback=lambda msg: self.signals.gesture_message.emit(msg),
            on_screenshot_confirm=lambda: self.signals.screenshot_modal.emit()
        )
        self.gesture_active = False
        self.sysmon = SystemMonitor()

        self.notif = NotificationSystem(
            on_reminder_callback=lambda msg: self.signals.gesture_message.emit(msg)
        )
        self.notif.start()

        self.computer_use = ComputerUse(
            on_status_callback=lambda s: self.signals.status_change.emit(s),
            on_message_callback=lambda m: self.signals.gesture_message.emit(m),
            on_start=lambda: self.signals.cu_started.emit(),
            on_stop=lambda: self.signals.cu_stopped.emit(),
            on_step=lambda s: self.signals.cu_step.emit(s)
        )

        # Floating overlay
        self.cu_overlay = ComputerUseOverlay()
        self.cu_overlay.stop_requested.connect(self._stop_computer_use)

        self._setup_ui()
        self._connect_signals()
        self._start_animation()

        # Personalized greeting
        greeting = self.assistant.get_greeting()
        self._append_jarvis(greeting)
        threading.Thread(target=lambda: self.voice.speak(greeting), daemon=True).start()

        # Wake word LAST — after all UI is ready
        self.wake_detector = WakeWordDetector(on_detected_callback=self._on_wake_word)
        self.wake_detector.start()

    def _stop_computer_use(self):
        self.computer_use.stop()
        self.cu_overlay.hide_overlay()
        self._append_jarvis("Computer control aborted, sir.")

    def _get_weather(self):
        self._append_jarvis("Fetching weather, sir...")
        def fetch():
            data, err = self.notif.get_weather("Pune")
            if err:
                self.signals.gesture_message.emit(f"Weather error: {err}")
            else:
                self.notif.toast("🌤 JARVIS Weather", data["summary"])
                self.signals.gesture_message.emit(data["summary"])
                threading.Thread(
                    target=lambda: self.voice.speak(data["summary"]),
                    daemon=True
                ).start()
        threading.Thread(target=fetch, daemon=True).start()

    def _open_reminders(self):
        dialog = ReminderDialog(self.notif.get_reminders(), self)
        dialog.reminder_added.connect(self._on_reminder_added)
        dialog.exec()

    def _on_reminder_added(self, message, due_dt):
        self.notif.add_reminder(message, due_dt)
        time_str = due_dt.strftime("%I:%M %p on %d %b")
        self._append_jarvis(f"Reminder set for {time_str} — '{message}'. I won't let you forget, sir.")

    def _open_settings(self):
        dialog = SettingsDialog(self)
        dialog.settings_saved.connect(self._apply_settings)
        dialog.exec()

    def _apply_settings(self, settings):
        # Apply name
        name = settings["general"]["name"]
        self.assistant.set_user_name(name)

        # Apply voice settings
        v = settings["voice"]
        self.voice.engine.setProperty('rate',   v["speed"])
        self.voice.engine.setProperty('volume', v["volume"])
        voices = self.voice.engine.getProperty('voices')
        for voice in voices:
            if v["gender"].lower() in voice.name.lower():
                self.voice.engine.setProperty('voice', voice.id)
                break

        self._append_jarvis(f"Settings saved. Welcome, {name}. All systems updated.")

    def _on_gesture(self, msg):
        self.signals.status_change.emit("GESTURE DETECTED")
        self._append_jarvis(msg)
        QTimer.singleShot(2000, lambda: self.signals.status_change.emit("ONLINE"))

    def _on_wake_word(self):
        """Called when 'Hey Jarvis' is detected."""
        # Don't trigger if already listening or processing
        if self.is_listening:
            return
        self.signals.status_change.emit("WAKE WORD DETECTED")
        self._append_jarvis("Yes sir, I'm listening...")
        self._toggle_voice()

    

    def _show_screenshot_modal(self):
        self.gesture_controller.modal_active = True
        self.gesture_controller.thumbs_up_confirm = False
        modal = ScreenshotModal(self, gesture_controller=self.gesture_controller)
        if modal.exec() == QDialog.DialogCode.Accepted:
            self.gesture_controller.modal_active = False
            # Delay so the modal fully disappears before capturing
            QTimer.singleShot(500, self._take_screenshot_after_modal)
        else:
            self.gesture_controller.modal_active = False
            self._append_jarvis("Screenshot cancelled.")

    def _take_screenshot_after_modal(self):
        self.gesture_controller.take_screenshot()
        self._append_jarvis("📸 Screenshot taken and saved to screenshots folder, sir.")

    # ── UI ───────────────────────────────────────────────────────────────────
    def _setup_ui(self):
        self.setWindowTitle("J.A.R.V.I.S")
        self.setMinimumSize(960, 700)
        self.setStyleSheet(self._stylesheet())

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(0)
        root.setContentsMargins(0, 0, 0, 0)

        root.addWidget(self._build_header())

        # Main area: chat + dashboard side by side
        main_area = QWidget()
        main_layout = QHBoxLayout(main_area)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(self._build_chat(), stretch=3)
        main_layout.addWidget(self._build_dashboard(), stretch=1)
        root.addWidget(main_area, stretch=1)

        root.addWidget(self._build_statusbar())
        root.addWidget(self._build_input())

    # ── Header ───────────────────────────────────────────────────────────────
    def _build_header(self):
        frame = QFrame()
        frame.setObjectName("header")
        frame.setFixedHeight(72)
        h = QHBoxLayout(frame)
        h.setContentsMargins(24, 0, 24, 0)
        h.setSpacing(16)

        self.arc_label = QLabel("⬡")
        self.arc_label.setObjectName("arc")
        self.arc_label.setFont(QFont("Segoe UI", 30))
        h.addWidget(self.arc_label)

        info = QVBoxLayout()
        info.setSpacing(2)
        t = QLabel("J.A.R.V.I.S")
        t.setObjectName("title")
        t.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        s = QLabel("Just A Rather Very Intelligent System")
        s.setObjectName("subtitle")
        s.setFont(QFont("Segoe UI", 8))
        info.addWidget(t)
        info.addWidget(s)
        h.addLayout(info)
        settings_btn = QPushButton("⚙")
        settings_btn.setObjectName("settingsBtn")
        settings_btn.setFixedSize(36, 36)
        settings_btn.setFont(QFont("Segoe UI", 16))
        settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_btn.setToolTip("Settings")
        settings_btn.clicked.connect(self._open_settings)
        h.addWidget(settings_btn)
        weather_btn = QPushButton("🌤")
        weather_btn.setObjectName("settingsBtn")
        weather_btn.setFixedSize(36, 36)
        weather_btn.setFont(QFont("Segoe UI", 16))
        weather_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        weather_btn.setToolTip("Get Weather")
        weather_btn.clicked.connect(self._get_weather)
        h.addWidget(weather_btn)

        reminder_btn = QPushButton("⏰")
        reminder_btn.setObjectName("settingsBtn")
        reminder_btn.setFixedSize(36, 36)
        reminder_btn.setFont(QFont("Segoe UI", 16))
        reminder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reminder_btn.setToolTip("Reminders")
        reminder_btn.clicked.connect(self._open_reminders)
        h.addWidget(reminder_btn)
        h.addStretch()

        self.online_dot = QLabel("● ONLINE")
        self.online_dot.setObjectName("onlineDot")
        self.online_dot.setFont(QFont("Consolas", 10))
        h.addWidget(self.online_dot)

        return frame

    # ── Chat area ────────────────────────────────────────────────────────────
    def _build_chat(self):
        frame = QFrame()
        frame.setObjectName("chatFrame")
        v = QVBoxLayout(frame)
        v.setContentsMargins(20, 16, 20, 16)

        self.chat = QTextEdit()
        self.chat.setObjectName("chat")
        self.chat.setReadOnly(True)
        self.chat.setFont(QFont("Segoe UI", 11))
        self.chat.document().setDocumentMargin(12)
        v.addWidget(self.chat)
        return frame

    def _build_dashboard(self):
        frame = QFrame()
        frame.setObjectName("dashboard")
        frame.setMinimumWidth(220)
        v = QVBoxLayout(frame)
        v.setContentsMargins(12, 16, 12, 16)
        v.setSpacing(12)

        # Title
        title = QLabel("◈  SYSTEM STATUS")
        title.setObjectName("dashTitle")
        title.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(title)

        # Stat cards
        self.cpu_bar    = self._stat_card(v, "CPU",     "0%",  "0 GHz")
        self.ram_bar    = self._stat_card(v, "RAM",     "0%",  "0 / 0 GB")
        self.disk_bar   = self._stat_card(v, "DISK",    "0%",  "0 / 0 GB")
        self.bat_bar    = self._stat_card(v, "BATTERY", "0%",  "N/A")
        self.net_lbl    = self._net_card(v)

        # Uptime
        self.uptime_lbl = QLabel("UPTIME: --")
        self.uptime_lbl.setObjectName("uptimeLbl")
        self.uptime_lbl.setFont(QFont("Consolas", 8))
        self.uptime_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.uptime_lbl)

        v.addStretch()

        # Start live updates
        self.dash_timer = QTimer()
        self.dash_timer.timeout.connect(self._refresh_dashboard)
        self.dash_timer.start(3000)  # update every 3 seconds
        QTimer.singleShot(100, self._refresh_dashboard)

        return frame

    def _stat_card(self, parent_layout, label, value, sub):
        card = QFrame()
        card.setObjectName("statCard")
        v = QVBoxLayout(card)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(4)

        # Header row
        row = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setObjectName("statLabel")
        lbl.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        val = QLabel(value)
        val.setObjectName("statValue")
        val.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        val.setAlignment(Qt.AlignmentFlag.AlignRight)
        row.addWidget(lbl)
        row.addWidget(val)
        v.addLayout(row)

        # Progress bar (custom drawn as QFrame)
        bar_bg = QFrame()
        bar_bg.setObjectName("barBg")
        bar_bg.setFixedHeight(4)
        bar_layout = QHBoxLayout(bar_bg)
        bar_layout.setContentsMargins(0, 0, 0, 0)
        bar_fill = QFrame()
        bar_fill.setObjectName("barFill")
        bar_fill.setFixedHeight(4)
        bar_layout.addWidget(bar_fill)
        bar_layout.addStretch()
        v.addWidget(bar_bg)

        # Sub label
        sub_lbl = QLabel(sub)
        sub_lbl.setObjectName("statSub")
        sub_lbl.setFont(QFont("Consolas", 7))
        v.addWidget(sub_lbl)

        parent_layout.addWidget(card)
        return {"val": val, "fill": bar_fill, "sub": sub_lbl, "bg": bar_bg}

    def _net_card(self, parent_layout):
        card = QFrame()
        card.setObjectName("statCard")
        v = QVBoxLayout(card)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(4)

        title = QLabel("NETWORK")
        title.setObjectName("statLabel")
        title.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        v.addWidget(title)

        up = QLabel("↑  0 KB/s")
        up.setObjectName("netUp")
        up.setFont(QFont("Consolas", 9))
        down = QLabel("↓  0 KB/s")
        down.setObjectName("netDown")
        down.setFont(QFont("Consolas", 9))
        v.addWidget(up)
        v.addWidget(down)

        sent = QLabel("Sent: 0 MB")
        sent.setObjectName("statSub")
        sent.setFont(QFont("Consolas", 7))
        recv = QLabel("Recv: 0 MB")
        recv.setObjectName("statSub")
        recv.setFont(QFont("Consolas", 7))
        v.addWidget(sent)
        v.addWidget(recv)

        parent_layout.addWidget(card)
        return {"up": up, "down": down, "sent": sent, "recv": recv}

    def _refresh_dashboard(self):
        threading.Thread(target=self._fetch_dashboard_data, daemon=True).start()

    def _fetch_dashboard_data(self):
        try:
            d = self.sysmon.get_all()
            # Use QTimer to update UI on main thread
            QTimer.singleShot(0, lambda: self._apply_dashboard(d))
        except Exception as e:
            print(f"[Dashboard Error] {e}")

    def _apply_dashboard(self, d):
        try:
            cpu = d["cpu"]
            self._update_bar(self.cpu_bar, cpu["percent"],
                             f'{cpu["percent"]}%',
                             f'{cpu["cores"]}C/{cpu["threads"]}T  {cpu["freq"]} GHz')

            ram = d["ram"]
            self._update_bar(self.ram_bar, ram["percent"],
                             f'{ram["percent"]}%',
                             f'{ram["used"]} / {ram["total"]} GB')

            disk = d["disk"]
            self._update_bar(self.disk_bar, disk["percent"],
                             f'{disk["percent"]}%',
                             f'{disk["used"]} / {disk["total"]} GB')

            bat = d["battery"]
            if bat["percent"] == -1:
                self._update_bar(self.bat_bar, 0, "N/A", "No battery")
            else:
                plug = "Charging" if bat["plugged"] else "Battery"
                self._update_bar(self.bat_bar, bat["percent"],
                                 f'{bat["percent"]}%',
                                 f'{plug} - {bat["time_left"]}')

            net = d["network"]
            spd = net["speed"]
            self.net_lbl["up"].setText(f'Up: {spd["up"]} KB/s')
            self.net_lbl["down"].setText(f'Dn: {spd["down"]} KB/s')
            self.net_lbl["sent"].setText(f'Sent: {net["sent"]} MB')
            self.net_lbl["recv"].setText(f'Recv: {net["recv"]} MB')

            self.uptime_lbl.setText(f'UPTIME: {d["uptime"]}')
        except Exception as e:
            print(f"[Dashboard Apply Error] {e}")

    def _update_bar(self, card, percent, value, sub):
        card["val"].setText(value)
        card["sub"].setText(sub)
        width = max(2, int(percent))
        # Color based on usage
        if percent > 85:
            color = "#ff4444"
        elif percent > 60:
            color = "#ffaa00"
        else:
            color = "#00d4ff"
        card["fill"].setStyleSheet(f"""
            background: {color};
            border-radius: 2px;
            min-width: {width}%;
            max-width: {width}%;
        """)

    # ── Status bar ───────────────────────────────────────────────────────────
    def _build_statusbar(self):
        frame = QFrame()
        frame.setObjectName("statusBar")
        frame.setFixedHeight(30)
        h = QHBoxLayout(frame)
        h.setContentsMargins(20, 0, 20, 0)

        self.status_lbl = QLabel("STATUS: ONLINE  │  MODEL: gemma4:e4b  │  WAKE WORD: ACTIVE  │  MEMORY: ACTIVE")
        self.status_lbl.setObjectName("statusLbl")
        self.status_lbl.setFont(QFont("Consolas", 8))
        h.addWidget(self.status_lbl)
        h.addStretch()

        clr = QPushButton("⟳  CLEAR MEMORY")
        clr.setObjectName("clearBtn")
        clr.setFont(QFont("Consolas", 8))
        clr.setCursor(Qt.CursorShape.PointingHandCursor)
        clr.clicked.connect(self._clear_memory)
        h.addWidget(clr)

        return frame

    # ── Input area ───────────────────────────────────────────────────────────
    def _build_input(self):
        frame = QFrame()
        frame.setObjectName("inputFrame")
        frame.setFixedHeight(72)
        h = QHBoxLayout(frame)
        h.setContentsMargins(20, 12, 20, 12)
        h.setSpacing(10)

        # Gesture button
        self.gesture_btn = QPushButton("🖐️")
        self.gesture_btn.setObjectName("micBtn")
        self.gesture_btn.setFixedSize(48, 48)
        self.gesture_btn.setFont(QFont("Segoe UI", 18))
        self.gesture_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.gesture_btn.setToolTip("Toggle Gesture Control")
        self.gesture_btn.clicked.connect(self._toggle_gestures)
        h.addWidget(self.gesture_btn)

        # Mic button
        self.mic_btn = QPushButton("🎤")
        self.mic_btn.setObjectName("micBtn")
        self.mic_btn.setFixedSize(48, 48)
        self.mic_btn.setFont(QFont("Segoe UI", 18))
        self.mic_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mic_btn.setToolTip("Voice Input")
        self.mic_btn.clicked.connect(self._toggle_voice)
        h.addWidget(self.mic_btn)

        # Text input
        self.input_box = QLineEdit()
        self.input_box.setObjectName("inputBox")
        self.input_box.setPlaceholderText("  Enter command or speak to JARVIS...")
        self.input_box.setFont(QFont("Segoe UI", 12))
        self.input_box.setFixedHeight(48)
        self.input_box.returnPressed.connect(self._send)
        h.addWidget(self.input_box)

        # Send button
        send = QPushButton("SEND  ➤")
        send.setObjectName("sendBtn")
        send.setFixedHeight(48)
        send.setMinimumWidth(110)
        send.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        send.setCursor(Qt.CursorShape.PointingHandCursor)
        send.clicked.connect(self._send)
        h.addWidget(send)

        cu_btn = QPushButton("🖥")
        cu_btn.setObjectName("micBtn")
        cu_btn.setFixedSize(48, 48)
        cu_btn.setFont(QFont("Segoe UI", 18))
        cu_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cu_btn.setToolTip("Computer Use — Let Jarvis control your screen")
        cu_btn.clicked.connect(self._send_computer_use)
        h.addWidget(cu_btn)

        return frame

    def _send_computer_use(self):
        task = self.input_box.text().strip()
        if not task:
            self._append_jarvis("Tell me what to do on your screen, sir.")
            return
        self.input_box.clear()
        self._append_user(task)
        self._append_jarvis(
            "Engaging computer control mode. I'll take over your screen. "
            "Move mouse to top-left corner to abort at any time, sir."
        )
        threading.Thread(
            target=lambda: self.computer_use.run_task(task),
            daemon=True
        ).start()

    def _toggle_gestures(self):
        if self.gesture_active:
            self.gesture_controller.stop()
            self.gesture_active = False
            self.gesture_btn.setText("🖐️")
            self.gesture_btn.setStyleSheet("")
            self._append_jarvis("Gesture control deactivated.")
            # Re-create controller for next use
            QTimer.singleShot(500, self._reset_gesture_controller)
        else:
            self.gesture_controller.start()
            self.gesture_active = True
            self.gesture_btn.setText("✋")
            self.gesture_btn.setStyleSheet("background:#0a2a0a; border-color:#00ff88;")
            self._append_jarvis("Gesture control activated! Show your hand to the camera, sir.")

    def _reset_gesture_controller(self):
        self.gesture_controller = GestureController(
            on_gesture_callback=lambda msg: self.signals.gesture_message.emit(msg),
            on_screenshot_confirm=lambda: self.signals.screenshot_modal.emit()
        )

    # ── Signal wiring ────────────────────────────────────────────────────────
    def _connect_signals(self):
        self.signals.response_ready.connect(self._on_response)
        self.signals.user_message.connect(self._on_voice_input)
        self.signals.status_change.connect(self._on_status)
        self.signals.listening_start.connect(lambda: self.online_dot.setStyleSheet("color:#ff4444;"))
        self.signals.listening_stop.connect(lambda: self.online_dot.setStyleSheet("color:#00d4ff;"))
        self.signals.gesture_message.connect(self._on_gesture)
        self.signals.screenshot_modal.connect(self._show_screenshot_modal)
        self.signals.cu_started.connect(self.cu_overlay.show_overlay)
        self.signals.cu_stopped.connect(self.cu_overlay.hide_overlay)
        self.signals.cu_step.connect(self.cu_overlay.set_step)

    # ── Actions ──────────────────────────────────────────────────────────────
    def _send(self):
        text = self.input_box.text().strip()
        if not text:
            return
        self.input_box.clear()
        self._append_user(text)
        self._run(text)

    def _toggle_voice(self):
        if self.is_listening:
            if self.voice_worker:
                self.voice_worker.stop()
            self.is_listening = False
            self.mic_btn.setText("🎤")
            self.mic_btn.setStyleSheet("")
        else:
            self.is_listening = True
            self.mic_btn.setText("🔴")
            self.mic_btn.setStyleSheet("background:#2a0a0a; border-color:#ff4444;")
            self.voice_worker = VoiceWorker(self.voice, self.signals)
            self.voice_worker.start()

    def _run(self, text):
        self.input_box.setEnabled(False)
        self.worker = AssistantWorker(self.assistant, self.computer, self.voice, text, self.signals)
        self.worker.finished.connect(lambda: self.input_box.setEnabled(True))
        self.worker.start()

    def _clear_memory(self):
        self.assistant.clear_memory()
        self.chat.clear()
        self._append_jarvis("Memory cleared. Starting fresh, sir.")

    # ── Slots ────────────────────────────────────────────────────────────────
    @pyqtSlot(str)
    def _on_response(self, text):
        clean = self._clean(text)
        self._append_jarvis(clean)

    @pyqtSlot(str)
    def _on_voice_input(self, text):
        if text.startswith("__CU__:"):
            task = text[7:]
            self.computer_use.run_task(task)
            return
        self._append_user(f"🎤 {text}")
        self.is_listening = False
        self.mic_btn.setText("🎤")
        self.mic_btn.setStyleSheet("")
        self._run(text)

    @pyqtSlot(str)
    def _on_status(self, status):
        self.status_lbl.setText(f"STATUS: {status}  │  MODEL: gemma4:e4b  │  WAKE WORD: ACTIVE  │  MEMORY: ACTIVE")
        self.online_dot.setText(f"● {status}")

    # ── Chat bubble rendering ────────────────────────────────────────────────
    def _append_jarvis(self, text):
        c = self.chat.textCursor()
        c.movePosition(QTextCursor.MoveOperation.End)
        c.insertHtml(f"""
            <div style="margin: 10px 0 10px 0;">
                <div style="margin-bottom:3px;">
                    <span style="
                        color:#00d4ff;
                        font-family:'Segoe UI';
                        font-size:10px;
                        font-weight:bold;
                        letter-spacing:2px;
                    ">◈ J.A.R.V.I.S</span>
                </div>
                <div style="
                    display:block;
                    background-color:#071828;
                    border-left: 3px solid #00d4ff;
                    border-radius: 0 8px 8px 0;
                    padding: 10px 14px;
                    color: #c8e8ff;
                    font-family: 'Segoe UI';
                    font-size: 12px;
                    line-height: 1.6;
                    max-width: 85%;
                ">{text}</div>
            </div>
            <div style="height:4px;"></div>
        """)
        self.chat.setTextCursor(c)
        self.chat.ensureCursorVisible()

    def _append_user(self, text):
        c = self.chat.textCursor()
        c.movePosition(QTextCursor.MoveOperation.End)
        c.insertHtml(f"""
            <div style="margin: 10px 0 10px 0; text-align:right;">
                <div style="margin-bottom:3px; text-align:right;">
                    <span style="
                        color:#7ab8ff;
                        font-family:'Segoe UI';
                        font-size:10px;
                        font-weight:bold;
                        letter-spacing:2px;
                    ">YOU ▶</span>
                </div>
                <div style="
                    display:inline-block;
                    background-color:#0a1f38;
                    border-right: 3px solid #3a8fff;
                    border-radius: 8px 0 0 8px;
                    padding: 10px 14px;
                    color: #ffffff;
                    font-family: 'Segoe UI';
                    font-size: 12px;
                    line-height: 1.6;
                    max-width: 85%;
                ">{text}</div>
            </div>
            <div style="height:4px;"></div>
        """)
        self.chat.setTextCursor(c)
        self.chat.ensureCursorVisible()

    # ── Helpers ──────────────────────────────────────────────────────────────
    def _clean(self, text):
        # Remove JSON action blocks
        text = re.sub(r'\{[^}]*"action"[^}]*\}', '', text, flags=re.DOTALL)
        # Convert **bold** to <b>
        text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
        # Convert *italic* to <i>
        text = re.sub(r'\*(.*?)\*', r'<i>\1</i>', text)
        # Convert bullet points to HTML
        text = re.sub(r'^\s*[\*\-]\s+', '• ', text, flags=re.MULTILINE)
        # Convert newlines to <br>
        text = text.replace('\n', '<br>')
        return text.strip()

    # ── Arc animation ────────────────────────────────────────────────────────
    def _start_animation(self):
        self._frames = ["⬡", "⬢", "⬡", "⬣"]
        self._fi = 0
        self._timer = QTimer()
        self._timer.timeout.connect(lambda: (
            self.arc_label.setText(self._frames[self._fi % len(self._frames)]),
            setattr(self, '_fi', self._fi + 1)
        ))
        self._timer.start(700)

    # ── Stylesheet ───────────────────────────────────────────────────────────
    def _stylesheet(self):
        return """
        QMainWindow, QWidget { background-color: #040c18; color: #00d4ff; }

        /* ── Header ── */
        #header {
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #040c18, stop:0.4 #071525, stop:1 #040c18);
            border-bottom: 2px solid #00d4ff;
        }
        #arc      { color: #00d4ff; }
        #title    { color: #00d4ff; letter-spacing: 6px; }
        #subtitle { color: #2a5a8a; letter-spacing: 3px; }
        #onlineDot { color: #00d4ff; letter-spacing: 1px; }

        /* ── Chat ── */
        #chatFrame  { background: #040c18; }
        #chat {
            background: #040c18;
            border: 1px solid #0a2540;
            border-radius: 8px;
            color: #c8e8ff;
            padding: 8px;
        }
        #chat QScrollBar:vertical {
            background: #040c18; width: 5px; border-radius: 3px;
        }
        #chat QScrollBar::handle:vertical {
            background: #0a3a6a; border-radius: 3px; min-height: 20px;
        }

        /* ── Status bar ── */
        #statusBar {
            background: #030a14;
            border-top: 1px solid #0a2540;
            border-bottom: 1px solid #0a2540;
        }
        #statusLbl { color: #1a4a7a; letter-spacing: 1px; }
        #clearBtn {
            background: transparent;
            color: #1a4a7a;
            border: 1px solid #0a2540;
            border-radius: 4px;
            padding: 2px 10px;
        }
        #clearBtn:hover { color: #ff5555; border-color: #ff5555; }

        /* ── Input ── */
        #inputFrame {
            background: #040c18;
            border-top: 2px solid #0a3060;
        }
        #inputBox {
            background: #071525;
            color: #ffffff;
            border: 1px solid #0a3060;
            border-radius: 8px;
            padding: 0 12px;
        }
        #inputBox:focus { border: 1px solid #00d4ff; }
        #inputBox::placeholder { color: #1a4a7a; }

        #sendBtn {
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #083060, stop:1 #0a50a0);
            color: #00d4ff;
            border: 1px solid #00d4ff;
            border-radius: 8px;
            letter-spacing: 1px;
        }
        #sendBtn:hover   { background: #0a4a90; }
        #sendBtn:pressed { background: #061828; }

        #micBtn {
            background: #071525;
            border: 1px solid #0a3060;
            border-radius: 24px;
        }
        #micBtn:hover { border-color: #00d4ff; background: #0a1f38; }
        /* ── Dashboard ── */
        #dashboard {
            background: #030a14;
            border-left: 1px solid #0a2540;
        }
        #dashTitle {
            color: #00d4ff;
            letter-spacing: 2px;
            padding-bottom: 4px;
            border-bottom: 1px solid #0a2540;
        }
        #statCard {
            background: #071525;
            border: 1px solid #0a2540;
            border-radius: 6px;
        }
        #statLabel { color: #3a7abd; }
        #statValue { color: #00d4ff; }
        #statSub   { color: #1a4a6a; }
        #barBg {
            background: #0a1f38;
            border-radius: 2px;
        }
        #barFill { border-radius: 2px; }
        #netUp   { color: #00ff88; }
        #netDown { color: #00d4ff; }
        #uptimeLbl { color: #1a4a6a; }
        #settingsBtn {
            background: transparent;
            border: 1px solid #0a2540;
            border-radius: 18px;
            color: #3a7abd;
        }
        #settingsBtn:hover { color: #00d4ff; border-color: #00d4ff; }
        """