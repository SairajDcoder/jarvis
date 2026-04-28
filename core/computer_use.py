import ollama
import pyautogui
import time
import base64
import os
import re
import json
import threading
from PIL import Image
from io import BytesIO
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor
try:
    import win32gui
    import win32con
    WIN32_AVAILABLE = True
except:
    WIN32_AVAILABLE = False

load_dotenv()

pyautogui.FAILSAFE = True
pyautogui.PAUSE    = 0.5


class ComputerUse:
    def __init__(self, on_status_callback=None, on_message_callback=None,
                 on_start=None, on_stop=None, on_step=None):
        self.status_cb  = on_status_callback
        self.message_cb = on_message_callback
        self.start_cb   = on_start
        self.stop_cb    = on_stop
        self.step_cb    = on_step

        self.running    = False
        self.thread     = None
        self.model      = "moondream"

        self._executor = ThreadPoolExecutor(max_workers=2)

        self.screen_w, self.screen_h = pyautogui.size()
        print(f"[ComputerUse] Ready — Screen: {self.screen_w}x{self.screen_h}")

    # ── Public ────────────────────────────────────────────────────────────────
    def run_task(self, task: str):
        if self.running:
            self._msg("Already running a task. Please wait, sir.")
            return
        self.thread = threading.Thread(
            target=self._task_loop, args=(task,), daemon=True
        )
        self.thread.start()

    def stop(self):
        self.running = False

    # ── Main loop ─────────────────────────────────────────────────────────────
    def _task_loop(self, task: str):
        self.running = True
        # Pre-check: if task involves Chrome, focus existing or open new
        chrome_keywords = ["chrome", "google", "browser", "website", "url",
                          "search", "youtube", "download", "browse", "open site"]
        if any(kw in task.lower() for kw in chrome_keywords):
            print("[ComputerUse] Task involves Chrome — focusing existing window")
            self._focus_or_open_chrome()
            time.sleep(1)
        if self.start_cb: self.start_cb()
        self._status("COMPUTER USE ACTIVE")
        self._msg(f"Task received: {task}")

        max_steps = 25
        step      = 0
        history   = []

        while self.running and step < max_steps:
            step += 1
            self._status(f"STEP {step}/{max_steps}")

            # Take screenshot
            screenshot_b64, screenshot_path = self._screenshot()

            # Ask moondream what to do
            actions, done, explanation = self._ask_model(
                task, screenshot_b64, history, step
            )

            self._msg(f"Step {step}: {explanation}")
            if self.step_cb: self.step_cb(f"Step {step}")

            if done:
                self._msg(f"Task complete! Finished in {step} steps.")
                break

            if not actions:
                self._msg("No actions returned — task may be stuck.")
                break

            # Execute actions
            for action in actions:
                if not self.running:
                    break
                self._execute(action)
                time.sleep(0.8)
                
                # After any action that opens Chrome, check for profile screen
                if action.get("type") in ["key", "hotkey"] and step <= 4:
                    time.sleep(1.5)
                    self._handle_chrome_profile()

            history.append({
                "step":        step,
                "explanation": explanation,
                "actions":     [a.get("type") for a in actions]
            })

        self.running = False
        if self.stop_cb: self.stop_cb()
        self._status("ONLINE")

    # ── Ask model ─────────────────────────────────────────────────────────────
    def _ask_model(self, task, screenshot_b64, history, step):
        history_text = ""
        if history:
            history_text = "\n".join(
                f"Step {h['step']}: {h['explanation']} — did: {h['actions']}"
                for h in history[-4:]
            )

        # ── Step 1: moondream describes the screen ──
        try:
            vision_response = ollama.chat(
                model="moondream",
                messages=[{
                    "role":    "user",
                    "content": "Describe everything you see on this screen in detail. Include all visible text, buttons, input fields, URLs, and their approximate positions (top/bottom/left/right/center).",
                    "images":  [screenshot_b64]
                }]
            )
            screen_description = vision_response["message"]["content"].strip()
        except Exception as e:
            screen_description = f"Could not read screen: {e}"

        print(f"[ComputerUse] Screen: {screen_description[:200]}...")

        # ── Step 2: gemma4 decides actions based on description ──
        prompt = f"""You are JARVIS, an AI controlling a Windows PC via keyboard and mouse.
        Screen size: {self.screen_w}x{self.screen_h} pixels.

        TASK: {task}

        WHAT IS CURRENTLY ON SCREEN:
        {screen_description}

        STEPS DONE SO FAR:
        {history_text or "None yet"}

        Based on what is on screen, decide the next 1-3 actions to complete the task.

        You MUST reply with ONLY this JSON format and nothing else:
        {{
        "explanation": "what you see and what you will do next",
        "done": false,
        "actions": [
            {{"type": "click", "x": 500, "y": 300}},
            {{"type": "double_click", "x": 500, "y": 300}},
            {{"type": "type", "text": "search text here"}},
            {{"type": "key", "key": "enter"}},
            {{"type": "hotkey", "keys": ["ctrl", "t"]}},
            {{"type": "scroll", "x": 500, "y": 400, "amount": 3}},
            {{"type": "wait", "seconds": 2}}
        ]
        }}

        Important rules:
        - Use realistic pixel coordinates based on screen description
        - Set done=true only when task is fully complete
        - Max 3 actions per step
        - NEVER open a new Chrome if Chrome is already visible on screen — just interact with it directly
        - To navigate in Chrome: click the address bar at top (around y=47) and type the URL
        - To open a new tab in Chrome: hotkey ctrl+t
        - Chrome address bar is usually around y=47 center of screen
        - Google search bar when on google.com is around center y=350
        - If you need Chrome and it's not open: use hotkey win+r, type chrome, press enter
        - Always click an input field before typing in it
        - Reply with ONLY the JSON object, no explanation, no markdown"""

        try:
            response = ollama.chat(
                model="qwen2.5:7b",
                messages=[{
                    "role":    "user",
                    "content": prompt
                }]
            )

            text = response["message"]["content"].strip()

            # Strip markdown fences
            text = re.sub(r'^```json\s*', '', text, flags=re.MULTILINE)
            text = re.sub(r'^```\s*',     '', text, flags=re.MULTILINE)
            text = re.sub(r'```$',        '', text, flags=re.MULTILINE)
            text = text.strip()

            # Extract JSON block
            match = re.search(r'\{.*\}', text, re.DOTALL)
            if match:
                text = match.group()

            data        = json.loads(text)
            explanation = data.get("explanation", "")
            done        = data.get("done", False)
            actions     = data.get("actions", [])
            return actions, done, explanation

        except json.JSONDecodeError as e:
            print(f"[ComputerUse] JSON error: {e}\nRaw: {text}")
            return [], False, "Could not parse action response"
        except Exception as e:
            print(f"[ComputerUse] Error: {e}")
            return [], True, f"Error: {e}"

    # ── Execute action ────────────────────────────────────────────────────────
    def _execute(self, action):
        t = action.get("type", "")
        print(f"[ComputerUse] → {action}")

        try:
            if t == "click":
                pyautogui.click(action["x"], action["y"])

            elif t == "double_click":
                pyautogui.doubleClick(action["x"], action["y"])

            elif t == "right_click":
                pyautogui.rightClick(action["x"], action["y"])

            elif t == "move":
                pyautogui.moveTo(action["x"], action["y"], duration=0.4)

            elif t == "type":
                # Clear field first then type
                pyautogui.hotkey("ctrl", "a")
                time.sleep(0.1)
                pyautogui.write(str(action["text"]), interval=0.04)

            elif t == "key":
                pyautogui.press(action["key"])

            elif t == "hotkey":
                pyautogui.hotkey(*action["keys"])

            elif t == "scroll":
                pyautogui.scroll(
                    action.get("amount", 3),
                    x=action.get("x", self.screen_w // 2),
                    y=action.get("y", self.screen_h // 2)
                )

            elif t == "wait":
                time.sleep(action.get("seconds", 1.5))

            else:
                print(f"[ComputerUse] Unknown action: {t}")

        except Exception as e:
            print(f"[ComputerUse] Action error ({t}): {e}")

    # ── Screenshot → base64 ───────────────────────────────────────────────────
    def _screenshot(self):
        # Capture at lower res to save VRAM and speed up moondream
        img = pyautogui.screenshot()
        img.thumbnail((1024, 576), Image.LANCZOS)   # smaller = faster

        tmp_path = os.path.join(
            os.path.dirname(__file__), "..", "data", "screen_tmp.png"
        )
        os.makedirs(os.path.dirname(tmp_path), exist_ok=True)
        img.save(tmp_path, optimize=True)

        buf = BytesIO()
        img.save(buf, format="PNG", optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        return b64, tmp_path

    # ── Helpers ───────────────────────────────────────────────────────────────
    def _status(self, msg):
        if self.status_cb:
            self.status_cb(msg)

    def _msg(self, msg):
        if self.message_cb:
            self.message_cb(msg)
        print(f"[ComputerUse] {msg}")

    def _focus_or_open_chrome(self):
        """Switch to existing Chrome window or open new one."""
        global WIN32_AVAILABLE
        if WIN32_AVAILABLE:
            # Search for existing Chrome window
            chrome_hwnd = None

            def enum_windows_callback(hwnd, _):
                nonlocal chrome_hwnd
                if win32gui.IsWindowVisible(hwnd):
                    title = win32gui.GetWindowText(hwnd)
                    if "chrome" in title.lower() or "google" in title.lower():
                        chrome_hwnd = hwnd
                return True

            win32gui.EnumWindows(enum_windows_callback, None)

            if chrome_hwnd:
                # Chrome already open — bring it to front
                print("[ComputerUse] Chrome already open — switching to it")
                win32gui.ShowWindow(chrome_hwnd, win32con.SW_RESTORE)
                win32gui.SetForegroundWindow(chrome_hwnd)
                time.sleep(0.8)
                return True
            else:
                # Chrome not open — launch it
                print("[ComputerUse] Chrome not found — opening new instance")
                pyautogui.hotkey('win', 'r')
                time.sleep(0.6)
                pyautogui.write('chrome', interval=0.05)
                pyautogui.press('enter')
                time.sleep(3)
                self._handle_chrome_profile()
                return False
        else:
            # Fallback without win32
            pyautogui.hotkey('win', 'r')
            time.sleep(0.6)
            pyautogui.write('chrome', interval=0.05)
            pyautogui.press('enter')
            time.sleep(3)
            return False

    def _handle_chrome_profile(self):
        """Detect Chrome profile screen and click Sairaj profile."""
        global WIN32_AVAILABLE
        screenshot_b64, _ = self._screenshot()
        vision_response = ollama.chat(
            model="moondream",
            messages=[{
                "role": "user",
                "content": "Is this a Chrome profile selection screen showing 'Who is using Chrome?' ? Reply YES or NO only.",
                "images": [screenshot_b64]
            }]
        )
        response = vision_response["message"]["content"].strip().upper()
        print(f"[ComputerUse] Profile screen detected: {response}")

        if "YES" in response:
            # Find Sairaj profile using vision
            vision_response2 = ollama.chat(
                model="moondream",
                messages=[{
                    "role": "user",
                    "content": "Find the profile named exactly 'Sairaj' (not Sairaj Patil, not Sairaj Arcade). What are its x and y pixel coordinates? Reply with just two numbers: x y",
                    "images": [screenshot_b64]
                }]
            )
            coords = vision_response2["message"]["content"].strip()
            numbers = re.findall(r'\d+', coords)
            if len(numbers) >= 2:
                x, y = int(numbers[0]), int(numbers[1])
                print(f"[ComputerUse] Clicking Sairaj profile at {x},{y}")
                pyautogui.click(x, y)
                time.sleep(2)
            else:
                # Hardcoded fallback based on typical Chrome profile position
                print("[ComputerUse] Using fallback Sairaj profile position")
                pyautogui.click(793, 505)
                time.sleep(2)