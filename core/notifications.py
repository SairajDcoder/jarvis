import threading
import time
import requests
from datetime import datetime, timedelta
from plyer import notification
import json
import os

REMINDERS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "reminders.json")


class NotificationSystem:
    def __init__(self, on_reminder_callback=None):
        self.callback  = on_reminder_callback   # fires when reminder triggers
        self.reminders = []
        self.running   = False
        self.thread    = None
        self._load_reminders()

    # ── Start background checker ──────────────────────────────────────────────
    def start(self):
        self.running = True
        self.thread  = threading.Thread(target=self._check_loop, daemon=True)
        self.thread.start()
        print("[JARVIS] Notification system online.")

    def stop(self):
        self.running = False

    # ── Reminder loop ─────────────────────────────────────────────────────────
    def _check_loop(self):
        while self.running:
            now = datetime.now()
            fired = []
            for r in self.reminders:
                due = datetime.fromisoformat(r["due"])
                if now >= due:
                    self._fire_reminder(r)
                    fired.append(r)
            for r in fired:
                self.reminders.remove(r)
            if fired:
                self._save_reminders()
            time.sleep(20)   # check every 20 seconds

    def _fire_reminder(self, r):
        msg = r["message"]
        self.toast("⏰ JARVIS Reminder", msg)
        if self.callback:
            self.callback(f"⏰ Reminder: {msg}")

    # ── Add reminder ──────────────────────────────────────────────────────────
    def add_reminder(self, message, due_dt):
        """
        due_dt: datetime object for when to fire
        """
        r = {
            "message": message,
            "due":     due_dt.isoformat(),
            "created": datetime.now().isoformat()
        }
        self.reminders.append(r)
        self._save_reminders()
        return r

    def get_reminders(self):
        return self.reminders

    def delete_reminder(self, index):
        if 0 <= index < len(self.reminders):
            self.reminders.pop(index)
            self._save_reminders()

    # ── Weather (Open-Meteo, no API key) ──────────────────────────────────────
    def get_weather(self, city="Pune"):
        try:
            # Step 1: geocode city → lat/lon
            geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1"
            geo     = requests.get(geo_url, timeout=5).json()
            if not geo.get("results"):
                return None, f"Could not find city: {city}"

            result = geo["results"][0]
            lat    = result["latitude"]
            lon    = result["longitude"]
            name   = result["name"]

            # Step 2: get weather
            wx_url = (
                f"https://api.open-meteo.com/v1/forecast"
                f"?latitude={lat}&longitude={lon}"
                f"&current=temperature_2m,relative_humidity_2m,"
                f"wind_speed_10m,weather_code,apparent_temperature"
                f"&timezone=auto"
            )
            wx = requests.get(wx_url, timeout=5).json()
            c  = wx["current"]

            temp       = c["temperature_2m"]
            feels_like = c["apparent_temperature"]
            humidity   = c["relative_humidity_2m"]
            wind       = c["wind_speed_10m"]
            code       = c["weather_code"]
            condition  = self._weather_code(code)

            summary = (
                f"{condition} in {name}. "
                f"{temp}°C, feels like {feels_like}°C. "
                f"Humidity {humidity}%, wind {wind} km/h."
            )
            return {
                "city":      name,
                "temp":      temp,
                "feels":     feels_like,
                "humidity":  humidity,
                "wind":      wind,
                "condition": condition,
                "summary":   summary
            }, None

        except Exception as e:
            return None, f"Weather fetch failed: {e}"

    def _weather_code(self, code):
        codes = {
            0:  "Clear sky ☀️",
            1:  "Mainly clear 🌤️",
            2:  "Partly cloudy ⛅",
            3:  "Overcast ☁️",
            45: "Foggy 🌫️",
            48: "Icy fog 🌫️",
            51: "Light drizzle 🌦️",
            53: "Drizzle 🌦️",
            55: "Heavy drizzle 🌧️",
            61: "Light rain 🌧️",
            63: "Rain 🌧️",
            65: "Heavy rain 🌧️",
            71: "Light snow 🌨️",
            73: "Snow 🌨️",
            75: "Heavy snow ❄️",
            80: "Rain showers 🌦️",
            81: "Showers 🌧️",
            82: "Heavy showers ⛈️",
            95: "Thunderstorm ⛈️",
            99: "Thunderstorm with hail ⛈️",
        }
        return codes.get(code, "Unknown conditions")

    # ── Windows toast ─────────────────────────────────────────────────────────
    def toast(self, title, message, timeout=6):
        try:
            notification.notify(
                title=title,
                message=message,
                app_name="J.A.R.V.I.S",
                timeout=timeout
            )
        except Exception as e:
            print(f"[Toast Error] {e}")

    # ── Persistence ───────────────────────────────────────────────────────────
    def _save_reminders(self):
        os.makedirs(os.path.dirname(REMINDERS_FILE), exist_ok=True)
        with open(REMINDERS_FILE, "w") as f:
            json.dump(self.reminders, f, indent=2)

    def _load_reminders(self):
        try:
            if os.path.exists(REMINDERS_FILE):
                with open(REMINDERS_FILE, "r") as f:
                    all_reminders = json.load(f)
                    # Only keep future reminders
                    now = datetime.now()
                    self.reminders = [
                        r for r in all_reminders
                        if datetime.fromisoformat(r["due"]) > now
                    ]
        except:
            self.reminders = []