import sys
import threading
import time
import subprocess
from PyQt6.QtWidgets import QApplication
from ui.window import JarvisWindow


def ensure_ollama():
    try:
        import ollama
        ollama.list()
        print("[JARVIS] Ollama is running.")
    except Exception:
        print("[JARVIS] Starting Ollama...")
        subprocess.Popen(
            ["ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        time.sleep(3)
        print("[JARVIS] Ollama started!")


def main():
    # Start Ollama in background — don't block UI
    threading.Thread(target=ensure_ollama, daemon=True).start()

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = JarvisWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()