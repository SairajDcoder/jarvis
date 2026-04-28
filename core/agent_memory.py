import json
import os
from datetime import datetime

MEMORY_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "agent_memory.json")


class AgentMemory:
    """Stores situations Jarvis has encountered and how they were resolved."""

    def __init__(self):
        self.data = {
            "situations": [],    # learned situations + solutions
            "preferences": {},   # user preferences (chrome profile etc)
        }
        self._load()

    def _load(self):
        try:
            if os.path.exists(MEMORY_FILE):
                with open(MEMORY_FILE, "r") as f:
                    saved = json.load(f)
                    self.data.update(saved)
        except:
            pass

    def save(self):
        os.makedirs(os.path.dirname(MEMORY_FILE), exist_ok=True)
        with open(MEMORY_FILE, "w") as f:
            json.dump(self.data, f, indent=2)

    def remember_situation(self, situation: str, solution: str):
        """Store a new situation + solution pair."""
        # Don't store duplicates
        for s in self.data["situations"]:
            if s["situation"].lower() == situation.lower():
                s["solution"] = solution
                s["updated"]  = datetime.now().isoformat()
                self.save()
                return

        self.data["situations"].append({
            "situation": situation,
            "solution":  solution,
            "created":   datetime.now().isoformat(),
            "updated":   datetime.now().isoformat(),
        })
        self.save()
        print(f"[AgentMemory] Learned: {situation[:60]}...")

    def find_solution(self, situation: str):
        """Check if we've seen this situation before."""
        situation_lower = situation.lower()
        for s in self.data["situations"]:
            keywords = s["situation"].lower().split()
            matches  = sum(1 for k in keywords if k in situation_lower)
            if matches >= max(2, len(keywords) // 2):
                print(f"[AgentMemory] Found solution for: {situation[:60]}")
                return s["solution"]
        return None

    def set_preference(self, key: str, value: str):
        self.data["preferences"][key] = value
        self.save()
        print(f"[AgentMemory] Preference set: {key} = {value}")

    def get_preference(self, key: str, default=None):
        return self.data["preferences"].get(key, default)

    def get_all_situations(self):
        return self.data["situations"]