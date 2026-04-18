import subprocess
import pyautogui
import psutil
import os
import json
import re
import webbrowser
from datetime import datetime

try:
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from comtypes import CLSCTX_ALL
    import ctypes
    PYCAW_AVAILABLE = True
except:
    PYCAW_AVAILABLE = False


class Computer:
    def execute(self, response_text):
        """Parse assistant response and execute if it contains an action."""
        json_match = re.search(r'\{.*?\}', response_text, re.DOTALL)
        if not json_match:
            return None
        
        try:
            command = json.loads(json_match.group())
            action = command.get("action")
            value = command.get("value", "")
            return self.run_action(action, value)
        except:
            return None

    def run_action(self, action, value=""):
        if action == "open_app":
            return self.open_app(value)
        elif action == "search_web":
            return self.search_web(value)
        elif action == "set_volume":
            return self.set_volume(int(value))
        elif action == "shutdown":
            os.system("shutdown /s /t 5")
            return "Shutting down in 5 seconds."
        elif action == "restart":
            os.system("shutdown /r /t 5")
            return "Restarting in 5 seconds."
        elif action == "sleep":
            os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
            return "Going to sleep."
        elif action == "take_screenshot":
            return self.take_screenshot()
        elif action == "type_text":
            pyautogui.write(value, interval=0.05)
            return f"Typed: {value}"
        elif action == "close_app":
            return self.close_app(value)
        return "Action not recognized."

    def open_app(self, app_name):
        apps = {
            "chrome": "chrome",
            "firefox": "firefox",
            "notepad": "notepad",
            "calculator": "calc",
            "explorer": "explorer",
            "cmd": "cmd",
            "spotify": "spotify",
            "vscode": "code",
            "word": "winword",
            "excel": "excel",
            "task manager": "taskmgr",
            "paint": "mspaint",
        }
        cmd = apps.get(app_name.lower(), app_name)
        try:
            subprocess.Popen(cmd)
            return f"Opening {app_name}."
        except:
            return f"Couldn't open {app_name}."

    def search_web(self, query):
        url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
        webbrowser.open(url)
        return f"Searching for: {query}"

    def set_volume(self, level):
        if PYCAW_AVAILABLE:
            try:
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = interface.QueryInterface(IAudioEndpointVolume)
                volume.SetMasterVolumeLevelScalar(level / 100, None)
                return f"Volume set to {level}%"
            except:
                pass
        os.system(f"nircmd.exe setsysvolume {int(level * 655.35)}")
        return f"Volume set to {level}%"

    def take_screenshot(self):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(os.path.expanduser("~"), "Desktop", f"jarvis_screenshot_{timestamp}.png")
        pyautogui.screenshot(path)
        return f"Screenshot saved to Desktop as jarvis_screenshot_{timestamp}.png"

    def close_app(self, app_name):
        for proc in psutil.process_iter(['name']):
            if app_name.lower() in proc.info['name'].lower():
                proc.kill()
                return f"Closed {app_name}."
        return f"App {app_name} not found."