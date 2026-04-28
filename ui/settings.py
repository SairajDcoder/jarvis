import json
import os
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
    QLabel, QLineEdit, QPushButton, QSlider, QComboBox,
    QCheckBox, QFrame, QSpacerItem, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

SETTINGS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "settings.json")

DEFAULT_SETTINGS = {
    "general": {
        "name":              "Sir",
        "greeting_enabled":  True,
        "personality":       "Witty & Sarcastic",
    },
    "voice": {
        "speed":             175,
        "volume":            1.0,
        "gender":            "Male",
        "enabled":           True,
    },
    "gestures": {
        "enabled":           True,
        "sensitivity":       75,
        "pinch_threshold":   6,
    },
    "appearance": {
        "accent_color":      "#00d4ff",
    }
}


def load_settings():
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, "r") as f:
                saved = json.load(f)
                # Merge with defaults so new keys always exist
                for section, values in DEFAULT_SETTINGS.items():
                    if section not in saved:
                        saved[section] = values
                    else:
                        for k, v in values.items():
                            if k not in saved[section]:
                                saved[section][k] = v
                return saved
    except:
        pass
    return json.loads(json.dumps(DEFAULT_SETTINGS))


def save_settings(settings):
    os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
    with open(SETTINGS_FILE, "w") as f:
        json.dump(settings, f, indent=2)


class SettingsDialog(QDialog):
    settings_saved = pyqtSignal(dict)   # emitted when user hits Save

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("J.A.R.V.I.S  —  Settings")
        self.setFixedSize(520, 480)
        self.setModal(True)
        self.settings = load_settings()
        self.setStyleSheet(self._stylesheet())
        self._build_ui()

    # ── UI ────────────────────────────────────────────────────────────────────
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Title bar ──
        title_bar = QFrame()
        title_bar.setObjectName("titleBar")
        title_bar.setFixedHeight(52)
        tb = QHBoxLayout(title_bar)
        tb.setContentsMargins(20, 0, 20, 0)
        icon = QLabel("⚙")
        icon.setFont(QFont("Segoe UI", 20))
        icon.setStyleSheet("color:#00d4ff;")
        title = QLabel("SYSTEM SETTINGS")
        title.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        title.setStyleSheet("color:#00d4ff; letter-spacing:3px;")
        tb.addWidget(icon)
        tb.addSpacing(10)
        tb.addWidget(title)
        tb.addStretch()
        root.addWidget(title_bar)

        # ── Tabs ──
        self.tabs = QTabWidget()
        self.tabs.setObjectName("tabs")
        self.tabs.addTab(self._general_tab(),    "  👤 General  ")
        self.tabs.addTab(self._voice_tab(),      "  🎤 Voice  ")
        self.tabs.addTab(self._gesture_tab(),    "  🖐 Gestures  ")
        self.tabs.addTab(self._appearance_tab(), "  🎨 Appearance  ")
        root.addWidget(self.tabs, stretch=1)

        # ── Bottom buttons ──
        btn_frame = QFrame()
        btn_frame.setObjectName("btnFrame")
        btn_frame.setFixedHeight(56)
        bh = QHBoxLayout(btn_frame)
        bh.setContentsMargins(20, 8, 20, 8)
        bh.setSpacing(10)
        bh.addStretch()

        reset_btn = QPushButton("↺  Reset Defaults")
        reset_btn.setObjectName("resetBtn")
        reset_btn.setFixedHeight(36)
        reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_btn.clicked.connect(self._reset_defaults)
        bh.addWidget(reset_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("cancelBtn")
        cancel_btn.setFixedHeight(36)
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        bh.addWidget(cancel_btn)

        save_btn = QPushButton("✓  Save Changes")
        save_btn.setObjectName("saveBtn")
        save_btn.setFixedHeight(36)
        save_btn.setMinimumWidth(130)
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._save)
        bh.addWidget(save_btn)

        root.addWidget(btn_frame)

    # ── General tab ───────────────────────────────────────────────────────────
    def _general_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(20, 20, 20, 20)
        v.setSpacing(16)

        v.addWidget(self._section_label("USER PROFILE"))

        # Name
        v.addWidget(self._field_label("Your Name (how Jarvis addresses you)"))
        self.name_input = QLineEdit(self.settings["general"]["name"])
        self.name_input.setObjectName("inputField")
        self.name_input.setFixedHeight(36)
        v.addWidget(self.name_input)

        # Personality
        v.addWidget(self._field_label("Personality Style"))
        self.personality_combo = QComboBox()
        self.personality_combo.setObjectName("combo")
        self.personality_combo.addItems([
            "Witty & Sarcastic",
            "Formal & Professional",
            "Friendly & Casual"
        ])
        idx = self.personality_combo.findText(self.settings["general"]["personality"])
        self.personality_combo.setCurrentIndex(max(idx, 0))
        v.addWidget(self.personality_combo)

        # Greeting toggle
        self.greeting_check = QCheckBox("  Play greeting when Jarvis starts")
        self.greeting_check.setObjectName("check")
        self.greeting_check.setChecked(self.settings["general"]["greeting_enabled"])
        v.addWidget(self.greeting_check)

        v.addStretch()
        return w

    # ── Voice tab ─────────────────────────────────────────────────────────────
    def _voice_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(20, 20, 20, 20)
        v.setSpacing(16)

        v.addWidget(self._section_label("VOICE OUTPUT"))

        # Enable voice
        self.voice_check = QCheckBox("  Enable voice responses")
        self.voice_check.setObjectName("check")
        self.voice_check.setChecked(self.settings["voice"]["enabled"])
        v.addWidget(self.voice_check)

        # Gender
        v.addWidget(self._field_label("Voice Gender"))
        self.voice_gender = QComboBox()
        self.voice_gender.setObjectName("combo")
        self.voice_gender.addItems(["Male", "Female"])
        self.voice_gender.setCurrentText(self.settings["voice"]["gender"])
        v.addWidget(self.voice_gender)

        # Speed slider
        self.speed_val = self.settings["voice"]["speed"]
        v.addWidget(self._field_label(f"Speech Speed  —  {self.speed_val} wpm"))
        self.speed_lbl = v.itemAt(v.count() - 1).widget()
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setObjectName("slider")
        self.speed_slider.setRange(100, 300)
        self.speed_slider.setValue(self.speed_val)
        self.speed_slider.valueChanged.connect(
            lambda val: self.speed_lbl.setText(f"Speech Speed  —  {val} wpm")
        )
        v.addWidget(self.speed_slider)

        # Volume slider
        vol_pct = int(self.settings["voice"]["volume"] * 100)
        v.addWidget(self._field_label(f"Voice Volume  —  {vol_pct}%"))
        self.vol_lbl = v.itemAt(v.count() - 1).widget()
        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setObjectName("slider")
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(vol_pct)
        self.vol_slider.valueChanged.connect(
            lambda val: self.vol_lbl.setText(f"Voice Volume  —  {val}%")
        )
        v.addWidget(self.vol_slider)

        v.addStretch()
        return w

    # ── Gestures tab ──────────────────────────────────────────────────────────
    def _gesture_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(20, 20, 20, 20)
        v.setSpacing(16)

        v.addWidget(self._section_label("GESTURE CONTROL"))

        self.gesture_check = QCheckBox("  Enable gesture control on startup")
        self.gesture_check.setObjectName("check")
        self.gesture_check.setChecked(self.settings["gestures"]["enabled"])
        v.addWidget(self.gesture_check)

        # Sensitivity
        sens = self.settings["gestures"]["sensitivity"]
        v.addWidget(self._field_label(f"Detection Sensitivity  —  {sens}%"))
        self.sens_lbl = v.itemAt(v.count() - 1).widget()
        self.sens_slider = QSlider(Qt.Orientation.Horizontal)
        self.sens_slider.setObjectName("slider")
        self.sens_slider.setRange(50, 100)
        self.sens_slider.setValue(sens)
        self.sens_slider.valueChanged.connect(
            lambda val: self.sens_lbl.setText(f"Detection Sensitivity  —  {val}%")
        )
        v.addWidget(self.sens_slider)

        # Pinch threshold
        pinch = self.settings["gestures"]["pinch_threshold"]
        v.addWidget(self._field_label(f"Pinch Threshold  —  {pinch}  (lower = easier to trigger)"))
        self.pinch_lbl = v.itemAt(v.count() - 1).widget()
        self.pinch_slider = QSlider(Qt.Orientation.Horizontal)
        self.pinch_slider.setObjectName("slider")
        self.pinch_slider.setRange(3, 12)
        self.pinch_slider.setValue(pinch)
        self.pinch_slider.valueChanged.connect(
            lambda val: self.pinch_lbl.setText(f"Pinch Threshold  —  {val}  (lower = easier to trigger)")
        )
        v.addWidget(self.pinch_slider)

        # Gesture map reference
        v.addWidget(self._section_label("GESTURE REFERENCE"))
        ref = [
            "☝  Index UP          →  Volume Up",
            "✌  Peace sign        →  Volume Down",
            "🤟 Swag (hold 1.5s)  →  Screenshot",
            "🤌 Pinch             →  Move Window",
            "🖐  Palm movement    →  Scroll",
        ]
        for line in ref:
            lbl = QLabel(line)
            lbl.setStyleSheet("color:#3a7abd; font-family:Consolas; font-size:10px;")
            v.addWidget(lbl)

        v.addStretch()
        return w

    # ── Appearance tab ────────────────────────────────────────────────────────
    def _appearance_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(20, 20, 20, 20)
        v.setSpacing(16)

        v.addWidget(self._section_label("ACCENT COLOR"))

        colors = [
            ("Cyan (Default)",  "#00d4ff"),
            ("Electric Blue",   "#3a8fff"),
            ("Arc Reactor",     "#00ffcc"),
            ("Red Alert",       "#ff4444"),
            ("Gold",            "#ffaa00"),
            ("Purple",          "#aa44ff"),
        ]

        self.color_btns = {}
        grid = QHBoxLayout()
        grid.setSpacing(10)

        current = self.settings["appearance"]["accent_color"]
        for name, hex_color in colors:
            btn = QPushButton()
            btn.setFixedSize(40, 40)
            btn.setToolTip(name)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            border = "3px solid white" if hex_color == current else "2px solid #0a2540"
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {hex_color};
                    border: {border};
                    border-radius: 20px;
                }}
                QPushButton:hover {{ border: 3px solid white; }}
            """)
            btn.clicked.connect(lambda checked, hx=hex_color: self._select_color(hx))
            self.color_btns[hex_color] = btn
            grid.addWidget(btn)

        grid.addStretch()
        v.addLayout(grid)

        self.color_preview = QLabel(f"Selected: {current}")
        self.color_preview.setStyleSheet(f"color:{current}; font-family:Consolas; font-size:11px;")
        v.addWidget(self.color_preview)

        v.addStretch()

        note = QLabel("Note: Accent color applies on next restart.")
        note.setStyleSheet("color:#1a4a6a; font-size:9px; font-family:Consolas;")
        v.addWidget(note)

        return w

    def _select_color(self, hex_color):
        self.settings["appearance"]["accent_color"] = hex_color
        self.color_preview.setText(f"Selected: {hex_color}")
        self.color_preview.setStyleSheet(f"color:{hex_color}; font-family:Consolas; font-size:11px;")
        for hx, btn in self.color_btns.items():
            border = "3px solid white" if hx == hex_color else "2px solid #0a2540"
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {hx};
                    border: {border};
                    border-radius: 20px;
                }}
                QPushButton:hover {{ border: 3px solid white; }}
            """)

    # ── Save / Reset ──────────────────────────────────────────────────────────
    def _save(self):
        self.settings["general"]["name"]             = self.name_input.text().strip() or "Sir"
        self.settings["general"]["personality"]      = self.personality_combo.currentText()
        self.settings["general"]["greeting_enabled"] = self.greeting_check.isChecked()

        self.settings["voice"]["enabled"]  = self.voice_check.isChecked()
        self.settings["voice"]["gender"]   = self.voice_gender.currentText()
        self.settings["voice"]["speed"]    = self.speed_slider.value()
        self.settings["voice"]["volume"]   = self.vol_slider.value() / 100.0

        self.settings["gestures"]["enabled"]         = self.gesture_check.isChecked()
        self.settings["gestures"]["sensitivity"]     = self.sens_slider.value()
        self.settings["gestures"]["pinch_threshold"] = self.pinch_slider.value()

        save_settings(self.settings)
        self.settings_saved.emit(self.settings)
        self.accept()

    def _reset_defaults(self):
        save_settings(DEFAULT_SETTINGS)
        self.settings = json.loads(json.dumps(DEFAULT_SETTINGS))
        self.reject()   # close and reopen fresh

    # ── Helpers ───────────────────────────────────────────────────────────────
    def _section_label(self, text):
        lbl = QLabel(text)
        lbl.setStyleSheet("""
            color: #00d4ff;
            font-family: Consolas;
            font-size: 10px;
            font-weight: bold;
            letter-spacing: 2px;
            border-bottom: 1px solid #0a2540;
            padding-bottom: 4px;
        """)
        return lbl

    def _field_label(self, text):
        lbl = QLabel(text)
        lbl.setStyleSheet("color:#3a7abd; font-family:'Segoe UI'; font-size:10px;")
        return lbl

    # ── Stylesheet ────────────────────────────────────────────────────────────
    def _stylesheet(self):
        return """
        QDialog { background: #040c18; }

        #titleBar {
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #040c18, stop:0.5 #071525, stop:1 #040c18);
            border-bottom: 2px solid #00d4ff;
        }

        QTabWidget::pane {
            background: #040c18;
            border: none;
            border-top: 1px solid #0a2540;
        }
        QTabBar::tab {
            background: #030a14;
            color: #1a4a7a;
            font-family: 'Segoe UI';
            font-size: 11px;
            padding: 8px 14px;
            border: none;
            border-bottom: 2px solid transparent;
        }
        QTabBar::tab:selected {
            color: #00d4ff;
            border-bottom: 2px solid #00d4ff;
            background: #040c18;
        }
        QTabBar::tab:hover { color: #7ab8ff; }

        QWidget { background: #040c18; }

        #inputField {
            background: #071525;
            color: #ffffff;
            border: 1px solid #0a3060;
            border-radius: 6px;
            padding: 0 10px;
            font-family: 'Segoe UI';
            font-size: 12px;
        }
        #inputField:focus { border: 1px solid #00d4ff; }

        #combo {
            background: #071525;
            color: #00d4ff;
            border: 1px solid #0a3060;
            border-radius: 6px;
            padding: 4px 10px;
            font-family: 'Segoe UI';
            font-size: 11px;
        }
        QComboBox::drop-down { border: none; }
        QComboBox QAbstractItemView {
            background: #071525;
            color: #00d4ff;
            selection-background-color: #0a3060;
        }

        #check {
            color: #c8e8ff;
            font-family: 'Segoe UI';
            font-size: 11px;
            spacing: 8px;
        }
        #check::indicator {
            width: 16px; height: 16px;
            border: 1px solid #0a3060;
            border-radius: 3px;
            background: #071525;
        }
        #check::indicator:checked {
            background: #00d4ff;
            border-color: #00d4ff;
        }

        #slider {
            height: 20px;
        }
        QSlider::groove:horizontal {
            background: #0a2540;
            height: 4px;
            border-radius: 2px;
        }
        QSlider::handle:horizontal {
            background: #00d4ff;
            width: 14px; height: 14px;
            margin: -5px 0;
            border-radius: 7px;
        }
        QSlider::sub-page:horizontal {
            background: #00d4ff;
            border-radius: 2px;
        }

        #btnFrame {
            background: #030a14;
            border-top: 1px solid #0a2540;
        }
        #saveBtn {
            background: #0a3a6a;
            color: #00d4ff;
            border: 1px solid #00d4ff;
            border-radius: 6px;
            font-family: 'Segoe UI';
            font-size: 11px;
            font-weight: bold;
        }
        #saveBtn:hover { background: #0a5a9a; }
        #cancelBtn {
            background: transparent;
            color: #3a7abd;
            border: 1px solid #0a2540;
            border-radius: 6px;
            font-family: 'Segoe UI';
            font-size: 11px;
            padding: 0 16px;
        }
        #cancelBtn:hover { color: #ffffff; border-color: #3a7abd; }
        #resetBtn {
            background: transparent;
            color: #3a5a7a;
            border: 1px solid #0a2540;
            border-radius: 6px;
            font-family: 'Segoe UI';
            font-size: 11px;
            padding: 0 16px;
        }
        #resetBtn:hover { color: #ff5555; border-color: #ff5555; }
        """