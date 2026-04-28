import ollama
from core.memory import Memory
from core.personality import Personality

class Assistant:
    def __init__(self):
        self.model       = "qwen2.5:7b"
        self.memory      = Memory()
        self.personality = Personality()

    def chat(self, user_input):
        # Auto-detect if user is telling us their name
        self._extract_and_remember(user_input)

        self.memory.add("user", user_input)
        self.personality.increment_interactions()

        messages = [
            {"role": "system", "content": self.personality.build_system_prompt()}
        ] + self.memory.get()

        response = ollama.chat(
            model=self.model,
            messages=messages
        )

        reply = response['message']['content']
        self.memory.add("assistant", reply)
        return reply

    def get_greeting(self):
        return self.personality.get_greeting()

    def set_user_name(self, name):
        self.personality.set_name(name)

    def remember(self, key, value):
        self.personality.remember(key, value)

    def add_fact(self, fact):
        self.personality.add_fact(fact)

    def clear_memory(self):
        self.memory.clear()

    def _extract_and_remember(self, text):
        """Auto-detect name and key facts from user input."""
        text_lower = text.lower()

        # Detect name
        for phrase in ["my name is ", "i am ", "i'm ", "call me "]:
            if phrase in text_lower:
                idx  = text_lower.index(phrase) + len(phrase)
                name = text[idx:].split()[0].strip(".,!?")
                if len(name) > 1 and name.isalpha():
                    self.personality.set_name(name.capitalize())
                    self.personality.add_fact(f"User's name is {name.capitalize()}")
                break

        # Detect preferences
        for phrase in ["i like ", "i love ", "i hate ", "i prefer ", "i enjoy ", "my favourite ", "my favorite "]:
            if phrase in text_lower:
                idx  = text_lower.index(phrase) + len(phrase)
                pref = text[idx:].split(".")[0].strip()
                if pref:
                    self.personality.add_fact(f"User said: I {phrase.strip()}{pref}")
                break