import time
from typing import Callable
import numpy as np
from moonshine_voice import (
    ModelArch,
    Transcriber,
    TranscriptEventListener,
    get_model_for_language,
)

STT_MODELS = {
    "Medium Streaming (245M)": ModelArch.MEDIUM_STREAMING,
    "Small Streaming (123M)": ModelArch.SMALL_STREAMING,
    "Tiny Streaming (34M)": ModelArch.TINY_STREAMING,
    "Base": ModelArch.BASE,
    "Tiny": ModelArch.TINY,
}


class _PTTListener(TranscriptEventListener):
    def __init__(self, on_partial: Callable[[str], None] | None = None):
        super().__init__()
        self.on_partial = on_partial
        self.completed: list[str] = []
        self.current_partial: str = ""

    def reset(self) -> None:
        self.completed.clear()
        self.current_partial = ""

    def on_line_started(self, event) -> None:
        self.current_partial = ""

    def on_line_text_changed(self, event) -> None:
        self.current_partial = (event.line.text or "").strip()
        if self.on_partial is not None:
            combined = " ".join(
                p for p in [*self.completed, self.current_partial] if p
            )
            self.on_partial(combined)

    def on_line_completed(self, event) -> None:
        text = (event.line.text or "").strip()
        if text:
            self.completed.append(text)
        self.current_partial = ""
        if self.on_partial is not None:
            self.on_partial(" ".join(self.completed))

    def collect_text(self) -> str:
        parts = list(self.completed)
        if self.current_partial:
            parts.append(self.current_partial)
        return " ".join(parts).strip()


class StreamingMoonshineSTT:
    def __init__(
        self,
        model_label: str = "Medium Streaming (245M)",
        language: str = "en",
        update_interval: float = 0.25,
        on_partial: Callable[[str], None] | None = None,
    ):
        self.language = language
        self.update_interval = update_interval
        self.model_label = model_label
        self.listener = _PTTListener(on_partial=on_partial)

        arch = STT_MODELS[model_label]
        model_path, resolved_arch = get_model_for_language(language, arch)
        self.transcriber = Transcriber(
            model_path=model_path,
            model_arch=resolved_arch,
            update_interval=update_interval,
        )
        self.transcriber.add_listener(self.listener)
        self._active = False
        self._t_release = 0.0

    def start_stream(self) -> None:
        self.listener.reset()
        self.transcriber.start()
        self._active = True

    def push_audio(self, chunk: np.ndarray, sample_rate: int = 16000) -> None:
        if self._active:
            self.transcriber.add_audio(chunk.astype(np.float32).tolist(), sample_rate)

    def finish_stream(self) -> tuple[str, dict]:
        if not self._active:
            return "", {"stt_ms": 0.0}
        self._t_release = time.perf_counter()
        self.transcriber.stop()
        self._active = False
        stt_ms = (time.perf_counter() - self._t_release) * 1000.0
        return self.listener.collect_text(), {"stt_ms": stt_ms}

    def close(self) -> None:
        try:
            if self._active:
                self.transcriber.stop()
                self._active = False
            self.transcriber.close()
        except Exception:
            pass