import cv2
import mediapipe as mp
import pyautogui
import threading
import time
import numpy as np
from datetime import datetime
import os
import subprocess

try:
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from comtypes import CLSCTX_ALL
    PYCAW_AVAILABLE = True
except:
    PYCAW_AVAILABLE = False

try:
    import win32gui
    import win32con
    import win32api
    WIN32_AVAILABLE = True
except:
    WIN32_AVAILABLE = False


class GestureController:
    def __init__(self, on_gesture_callback=None, on_screenshot_confirm=None):
        self.callback           = on_gesture_callback
        self.screenshot_confirm = on_screenshot_confirm  # called to show modal
        self.running            = False
        self.thread             = None
        self.cap                = None

        # Mediapipe
        self.mp_hands = mp.solutions.hands
        self.mp_draw  = mp.solutions.drawing_utils
        self.hands    = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=0.78,
            min_tracking_confidence=0.78
        )

        

        # Volume
        self.volume_obj = None
        if PYCAW_AVAILABLE:
            try:
                devices         = AudioUtilities.GetSpeakers()
                interface       = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                self.volume_obj = interface.QueryInterface(IAudioEndpointVolume)
            except:
                pass

        # Scroll state
        self.prev_palm_y      = None
        self.last_scroll_time = None 
        self.scroll_history   = []

        # Pinch / window move state
        self.pinch_active     = False
        self.pinch_start_x    = None
        self.pinch_start_y    = None
        self.window_start_x   = None
        self.window_start_y   = None
        self.target_hwnd      = None

        # Swag gesture hold timer (must hold 1.5s to confirm)
        self.swag_start       = None
        self.swag_confirmed   = False

        # Thumbs-up gesture flag (used to confirm screenshot modal)
        self.thumbs_up_confirm = False
        self.modal_active      = False  # only detect thumbs-up when modal is open

        # General cooldown per gesture
        self.last_times = {}
        self.cooldowns  = {
            "VOLUME_UP":    0.3,
            "VOLUME_DOWN":  0.3,
            "SWAG":         3.0,
            "SCROLL":       0.0,   # no cooldown, continuous
        }

        # Previous state for transitions
        self.prev_state = None

    # ── Public ───────────────────────────────────────────────────────────────
    def start(self):
        if self.running:
            return
        self.running = True
        self.thread  = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        print("[JARVIS] Gesture control started!")

    def stop(self):
        self.running = False
        # Thread will clean up cv2 itself

    # ── Core loop ─────────────────────────────────────────────────────────────
    def _run(self):
        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                continue

            frame  = cv2.flip(frame, 1)
            h, w   = frame.shape[:2]
            rgb    = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = self.hands.process(rgb)

            gesture = None
            label   = ""

            if result.multi_hand_landmarks:
                for hand_lm in result.multi_hand_landmarks:
                    # Draw landmarks
                    self.mp_draw.draw_landmarks(
                        frame, hand_lm, self.mp_hands.HAND_CONNECTIONS,
                        self.mp_draw.DrawingSpec(color=(0, 212, 255), thickness=2, circle_radius=4),
                        self.mp_draw.DrawingSpec(color=(0, 100, 200), thickness=2)
                    )

                    lm      = hand_lm.landmark
                    fingers = self._count_fingers(lm)
                    gesture, label = self._classify(lm, fingers, w, h, frame)

            else:
                # Hand lost — reset states
                self.prev_palm_y    = None
                self.last_scroll_time = None
                self.scroll_history = []
                self.swag_start     = None
                self.pinch_active   = False
                self.prev_state     = None

            # Show label
            if label:
                cv2.putText(frame, f"[ {label} ]", (10, 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 212, 255), 2)

            self._draw_hud(frame, w, h)
            cv2.imshow("J.A.R.V.I.S  |  Gesture Control  |  Q to close", frame)

            # Fire gesture
            if gesture:
                self._fire(gesture)

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

        # Cleanup inside thread
        if self.cap:
            self.cap.release()
        cv2.destroyAllWindows()
        self.running = False
        print("[JARVIS] Gesture control stopped.")

    # ── Finger counting ───────────────────────────────────────────────────────
    def _count_fingers(self, lm):
        tips    = [4, 8, 12, 16, 20]
        fingers = []
        # Thumb (x-axis)
        fingers.append(1 if lm[4].x < lm[3].x else 0)
        # Other fingers (y-axis)
        for tip in tips[1:]:
            fingers.append(1 if lm[tip].y < lm[tip - 2].y else 0)
        return fingers  # [thumb, index, middle, ring, pinky]

    # ── Gesture classification ────────────────────────────────────────────────
    def _classify(self, lm, fingers, w, h, frame):
        thumb, index, middle, ring, pinky = fingers
        count = sum(fingers)

        # ── Pinch detection ──
        thumb_tip  = np.array([lm[4].x, lm[4].y])
        index_tip  = np.array([lm[8].x, lm[8].y])
        pinch_dist = np.linalg.norm(thumb_tip - index_tip)

        if pinch_dist < 0.06 and middle == 0 and ring == 0 and pinky == 0:
            return self._handle_pinch(lm, w, h, frame), "PINCH - Move Window"

        # ── Swag: index + pinky + thumb up, middle + ring closed ──
        if index == 1 and pinky == 1 and thumb == 1 and middle == 0 and ring == 0:
            return self._handle_swag(frame, w, h), "SWAG - Hold for screenshot"



        # ── Peace sign: index + middle up, others closed → Volume Down ──
        if index == 1 and middle == 1 and thumb == 0 and ring == 0 and pinky == 0:
            return "VOLUME_DOWN", "PEACE - Volume Down"

        # ── Single index finger pointing UP → Volume Up ──
        if count == 1 and index == 1:
            tip_y    = lm[8].y   # index fingertip
            base_y   = lm[5].y   # index finger base knuckle
            # Use knuckle as reference — more reliable than wrist
            if tip_y < base_y - 0.04:
                return "VOLUME_UP", "INDEX UP - Volume Up"

        # ── Thumbs up: only thumb up, all others closed → confirm screenshot (only when modal is active) ──
        if self.modal_active and thumb == 1 and index == 0 and middle == 0 and ring == 0 and pinky == 0:
            self.thumbs_up_confirm = True
            if self.callback:
                self.callback("👍 Thumbs up detected — confirming screenshot!")
            return None, "👍 THUMBS UP - Confirm"

        # ── Open palm (4-5 fingers) → smooth scroll ──
        if count >= 4:
            result = self._handle_scroll(lm, w, h)
            return result, "PALM - Scroll"

        # Reset states when no gesture
        self.swag_start     = None
        self.swag_confirmed = False
        self.pinch_active   = False
        self.prev_palm_y    = None
        self.last_scroll_time = None

        return None, ""

    # ── Swag: must hold 1.5s then shows modal ────────────────────────────────
    def _handle_swag(self, frame, w, h):
        now = time.time()
        if self.swag_start is None:
            self.swag_start     = now
            self.swag_confirmed = False

        held = now - self.swag_start

        # Draw hold progress bar
        progress = min(held / 1.5, 1.0)
        bar_w    = int(progress * (w - 40))
        cv2.rectangle(frame, (20, h - 170), (w - 20, h - 158), (0, 40, 80), -1)
        cv2.rectangle(frame, (20, h - 170), (20 + bar_w, h - 158), (0, 212, 255), -1)
        cv2.putText(frame, f"Hold... {int(progress*100)}%", (20, h - 173),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 212, 255), 1)

        if held >= 1.5 and not self.swag_confirmed:
            self.swag_confirmed = True
            self.swag_start     = None
            return "SWAG"

        return None

    # ── Pinch: move active window ─────────────────────────────────────────────
    def _handle_pinch(self, lm, w, h, frame):
        cx = int(((lm[4].x + lm[8].x) / 2) * w)
        cy = int(((lm[4].y + lm[8].y) / 2) * h)

        sw, sh   = pyautogui.size()
        screen_x = int(cx / w * sw)
        screen_y = int(cy / h * sh)

        if not self.pinch_active:
            self.pinch_active  = True
            self.pinch_start_x = screen_x
            self.pinch_start_y = screen_y

            if WIN32_AVAILABLE:
                self.target_hwnd = win32gui.GetForegroundWindow()
                # ── Restore if maximized so it can be moved ──
                placement = win32gui.GetWindowPlacement(self.target_hwnd)
                if placement[1] == win32con.SW_SHOWMAXIMIZED:
                    win32gui.ShowWindow(self.target_hwnd, win32con.SW_RESTORE)
                    time.sleep(0.15)  # let it restore before reading position

                rect = win32gui.GetWindowRect(self.target_hwnd)
                self.window_start_x = rect[0]
                self.window_start_y = rect[1]
            return None

        dx = screen_x - self.pinch_start_x
        dy = screen_y - self.pinch_start_y

        if WIN32_AVAILABLE and self.target_hwnd and (abs(dx) > 3 or abs(dy) > 3):
            new_x = self.window_start_x + dx
            new_y = self.window_start_y + dy
            rect  = win32gui.GetWindowRect(self.target_hwnd)
            win_w = rect[2] - rect[0]
            win_h = rect[3] - rect[1]
            win32gui.MoveWindow(self.target_hwnd, new_x, new_y, win_w, win_h, True)

        # Draw pinch dot
        cv2.circle(frame, (cx, cy), 12, (0, 212, 255), 2)
        cv2.putText(frame, f"PINCH ({dx:+d},{dy:+d})", (cx + 15, cy),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 212, 255), 1)
        return None

    # ── Smooth scroll based on palm movement speed ────────────────────────────
    def _handle_scroll(self, lm, w, h):
        # Use average Y of all 5 fingertips as palm reference
        fingertip_ids = [8, 12, 16, 20]
        palm_y = np.mean([lm[i].y for i in fingertip_ids])

        now = time.time()

        if self.prev_palm_y is None:
            self.prev_palm_y      = palm_y
            self.last_scroll_time = now
            return None

        # Time delta for consistent speed regardless of FPS
        dt    = max(now - self.last_scroll_time, 0.001)
        delta = palm_y - self.prev_palm_y          # positive = moved DOWN
        speed = delta / dt                          # units per second

        self.prev_palm_y      = palm_y
        self.last_scroll_time = now

        # Dead zone — ignore tiny tremors
        if abs(speed) < 0.03:
            return None

        # Map speed to scroll amount — faster hand = more scroll
        scroll_amount = int(np.interp(abs(speed), [0.03, 1.5], [2, 30]))
        scroll_amount = max(1, min(scroll_amount, 25))

        if delta < 0:
            # Palm moved UP → scroll UP
            pyautogui.scroll(scroll_amount)
            if self.callback:
                self.callback(f"⬆️ Scroll up x{scroll_amount}")
        else:
            # Palm moved DOWN → scroll DOWN
            pyautogui.scroll(-scroll_amount)
            if self.callback:
                self.callback(f"⬇️ Scroll down x{scroll_amount}")

        return None

    # ── Fire with cooldown ────────────────────────────────────────────────────
    def _fire(self, gesture):
        if gesture is None:
            return
        now      = time.time()
        cooldown = self.cooldowns.get(gesture, 1.0)
        last     = self.last_times.get(gesture, 0)

        if now - last < cooldown:
            return

        self.last_times[gesture] = now
        print(f"[JARVIS] Gesture → {gesture}")

        if gesture == "VOLUME_UP":
            self._change_volume(+0.06)
            if self.callback: self.callback("🔊 Volume up")

        elif gesture == "VOLUME_DOWN":
            self._change_volume(-0.06)
            if self.callback: self.callback("🔉 Volume down")

        elif gesture == "SWAG":
            # Show confirmation modal in UI
            if self.screenshot_confirm:
                self.screenshot_confirm()



    # ── Take screenshot (called after modal confirm) ───────────────────────────
    def take_screenshot(self):
        ts  = datetime.now().strftime("%Y%m%d_%H%M%S")
        # Save inside project's screenshots folder
        project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        ss_dir = os.path.join(project_dir, "screenshots")
        os.makedirs(ss_dir, exist_ok=True)
        path = os.path.join(ss_dir, f"jarvis_{ts}.png")
        pyautogui.screenshot(path)
        if self.callback:
            self.callback(f"📸 Screenshot saved to screenshots/jarvis_{ts}.png")

    # ── Volume helper ─────────────────────────────────────────────────────────
    def _change_volume(self, delta):
        if self.volume_obj:
            current = self.volume_obj.GetMasterVolumeLevelScalar()
            new_vol = max(0.0, min(1.0, current + delta))
            self.volume_obj.SetMasterVolumeLevelScalar(new_vol, None)
        else:
            if delta > 0:
                for _ in range(2): pyautogui.press('volumeup')
            else:
                for _ in range(2): pyautogui.press('volumedown')

    # ── HUD overlay ───────────────────────────────────────────────────────────
    def _draw_hud(self, frame, w, h):
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, h - 120), (w, h), (5, 13, 26), -1)
        cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)

        guide = [
            "  [1] Index UP = Vol Up        [PEACE] = Vol Down",
            "  [SWAG] Hold 1.5s = Screenshot Confirm",
            "  [PINCH] = Move Window",
        ]
        for i, line in enumerate(guide):
            cv2.putText(frame, line, (10, h - 90 + i * 28),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.50, (0, 180, 220), 1)

        cv2.rectangle(frame, (0, 0), (w, 58), (5, 13, 26), -1)
        cv2.putText(frame, "J.A.R.V.I.S  |  GESTURE CONTROL  |  ACTIVE",
                    (10, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (0, 212, 255), 2)