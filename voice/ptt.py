import ctypes
import queue
import threading
import time
from collections import deque

import numpy as np
import sounddevice as sd

from voice.stt import StreamingMoonshineSTT

SAMPLE_RATE = 16000
FRAME_SIZE = 512
VK_RCONTROL = 0xA3
_user32 = ctypes.windll.user32


class VoiceInput:
    def __init__(self, model_label="Medium Streaming (245M)", on_partial=None):
        self.stt = StreamingMoonshineSTT(model_label=model_label, on_partial=on_partial)
        self._q = queue.Queue()
        self._pre_roll = deque(maxlen=5)   # ~160ms so the first syllable isn't clipped
        self._recording = False
        self._drained = threading.Event()
        self._lock = threading.Lock()

        # audio is pushed to the STT from a separate thread, so the
        # audio callback never blocks on the model
        threading.Thread(target=self._pump, daemon=True).start()

        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="float32",
            blocksize=FRAME_SIZE, callback=self._on_audio,
        )
        self._stream.start()

    def _on_audio(self, indata, frames, time_info, status):
        frame = indata[:, 0].copy()
        if self._recording:
            self._q.put(frame)
        else:
            self._pre_roll.append(frame)

    def _pump(self):
        while True:
            frame = self._q.get()
            if frame is None:          # sentinel: everything before it is pushed
                self._drained.set()
            else:
                self.stt.push_audio(frame, SAMPLE_RATE)

    def start(self):
        with self._lock:
            if self._recording:
                return
            self.stt.start_stream()
            for f in list(self._pre_roll):
                self._q.put(f)
            self._recording = True

    def stop(self) -> str:
        with self._lock:
            if not self._recording:
                return ""
            self._recording = False
            self._drained.clear()
            self._q.put(None)
            self._drained.wait(timeout=2)
            text, _stats = self.stt.finish_stream()
        return text.strip(" ,.!?;:") or text.strip()

    # --- hotkey helpers (CLI) ---
    @staticmethod
    def _rctrl_down() -> bool:
        return bool(_user32.GetAsyncKeyState(VK_RCONTROL) & 0x8000)

    def listen_once(self, poll=0.02) -> str:
        """Block until Right Ctrl is pressed, record while held, return the text."""
        while not self._rctrl_down():
            time.sleep(poll)
        self.start()
        while self._rctrl_down():
            time.sleep(poll)
        return self.stop()

    def close(self):
        self._stream.stop()
        self._stream.close()
        self.stt.close()