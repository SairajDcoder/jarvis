import threading
import numpy as np
import pyaudio
from openwakeword.model import Model
import time

class WakeWordDetector:
    def __init__(self, on_detected_callback):
        self.callback  = on_detected_callback
        self.running   = False
        self.thread    = None

        print("[JARVIS] Loading wake word model...")
        self.model = Model(
            wakeword_models=["hey_jarvis"],  # built-in model
            inference_framework="onnx"
        )
        print("[JARVIS] Wake word model loaded!")

    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        print("[JARVIS] Say 'Hey Jarvis' to activate!")

    def stop(self):
        self.running = False

    def _run(self):
        audio = pyaudio.PyAudio()
        stream = audio.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=16000,
            input=True,
            frames_per_buffer=1280
        )

        print("[JARVIS] Listening for wake word...")
        cooldown = 0  # prevent double triggers

        try:
            while self.running:
                raw = stream.read(1280, exception_on_overflow=False)
                pcm = np.frombuffer(raw, dtype=np.int16)
                self.model.predict(pcm)

                scores = self.model.prediction_buffer
                for key in scores:
                    score = list(scores[key])[-1]
                    if score > 0.5 and cooldown == 0:
                        print(f"[JARVIS] Wake word detected! (score: {score:.2f})")
                        self.callback()
                        cooldown = 30

                if cooldown > 0:
                    cooldown -= 1

                time.sleep(0.01)   # ← reduces CPU usage

        except Exception as e:
            print(f"[WakeWord Error] {e}")
        finally:
            stream.stop_stream()
            stream.close()
            audio.terminate()