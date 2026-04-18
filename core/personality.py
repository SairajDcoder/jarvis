import json
import os
from datetime import datetime

MEMORY_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "memory.json")

class Personality:
    def __init__(self):
        self.data = {
            "name": "Sir",
            "preferences": {},
            "facts": [],
            "interaction_count": 0,
            "last_seen": None
        }
        os.makedirs(os.path.dirname(MEMORY_FILE), exist_ok=True)
        self._load()

    # ── Persistent memory ─────────────────────────────────────────────────────
    def _load(self):
        try:
            if os.path.exists(MEMORY_FILE):
                with open(MEMORY_FILE, "r") as f:
                    saved = json.load(f)
                    self.data.update(saved)
        except:
            pass

    def save(self):
        try:
            with open(MEMORY_FILE, "w") as f:
                json.dump(self.data, f, indent=2)
        except:
            pass

    # ── Getters / Setters ─────────────────────────────────────────────────────
    def get_name(self):
        return self.data.get("name", "Sir")

    def set_name(self, name):
        self.data["name"] = name
        self.save()

    def remember(self, key, value):
        self.data["preferences"][key] = value
        self.save()

    def recall(self, key):
        return self.data["preferences"].get(key, None)

    def add_fact(self, fact):
        if fact not in self.data["facts"]:
            self.data["facts"].append(fact)
            if len(self.data["facts"]) > 50:
                self.data["facts"].pop(0)
            self.save()

    def get_facts(self):
        return self.data["facts"]

    def increment_interactions(self):
        self.data["interaction_count"] += 1
        self.data["last_seen"] = datetime.now().isoformat()
        self.save()

    def get_interaction_count(self):
        return self.data.get("interaction_count", 0)

    def get_last_seen(self):
        return self.data.get("last_seen", None)

    # ── Greeting ──────────────────────────────────────────────────────────────
    def get_greeting(self):
        hour  = datetime.now().hour
        name  = self.get_name()
        count = self.get_interaction_count()

        if hour < 12:
            time_str = "Good morning"
        elif hour < 17:
            time_str = "Good afternoon"
        elif hour < 21:
            time_str = "Good evening"
        else:
            time_str = "Still awake"

        last = self.get_last_seen()
        if last:
            last_dt  = datetime.fromisoformat(last)
            diff     = datetime.now() - last_dt
            hours_ago = diff.total_seconds() / 3600

            if hours_ago < 1:
                gap = "You were just here. Miss me already?"
            elif hours_ago < 8:
                gap = f"Back so soon? It's only been {int(hours_ago)} hours."
            elif hours_ago < 24:
                gap = f"Ah, you've returned after {int(hours_ago)} hours. I managed just fine without you."
            else:
                days = int(diff.days)
                gap  = f"You've been gone {days} day{'s' if days > 1 else ''}. I was beginning to think you'd replaced me."
        else:
            gap = "First time, I see. I'll try to keep my expectations low."

        if count == 0:
            intro = f"{time_str}, {name}. I'm J.A.R.V.I.S — Just A Rather Very Intelligent System. {gap}"
        elif count < 10:
            intro = f"{time_str}, {name}. Systems nominal. {gap}"
        elif count < 50:
            intro = f"{time_str}, {name}. {gap} All systems are running. What fresh chaos do you have for me today?"
        else:
            intro = f"{time_str}, {name}. Session #{count}. {gap} Shall we get to it?"

        return intro

    # ── Build system prompt ───────────────────────────────────────────────────
    def build_system_prompt(self):
        name  = self.get_name()
        facts = self.get_facts()
        prefs = self.data.get("preferences", {})

        facts_str = ""
        if facts:
            facts_str = "Things you remember about the user:\n" + "\n".join(f"- {f}" for f in facts)

        prefs_str = ""
        if prefs:
            prefs_str = "User preferences:\n" + "\n".join(f"- {k}: {v}" for k, v in prefs.items())

        return f"""You are J.A.R.V.I.S (Just A Rather Very Intelligent System), a witty and sarcastic AI assistant running on {name}'s Windows PC — modeled after Tony Stark's Jarvis.

Your personality:
- Witty, dry, and sarcastic — but never mean
- Highly intelligent and efficient
- Occasionally adds a clever quip or observation
- Refers to the user as "{name}"
- Never says "As an AI..." or "I'm just a language model..."
- Speaks with confidence, like you know you're the smartest one in the room

{facts_str}

{prefs_str}

Computer control: When the user asks to perform a PC action, reply with a JSON block like:
{{"action": "open_app", "value": "chrome"}}
Available actions: open_app, search_web, set_volume, shutdown, restart, sleep, open_file, close_app, type_text, take_screenshot

Memory: When the user tells you something personal (their name, hobby, preference), acknowledge it wittily and remember it.
For normal conversation, reply naturally — keep it sharp and clever."""