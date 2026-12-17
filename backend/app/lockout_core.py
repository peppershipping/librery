"""
Счётчик неудачных попыток входа (чистая логика, без FastAPI): фиксированное окно на ключ.
Используется модулем lockout.py (ТЗ №20, п. 5.4 — защита от подбора пароля).
"""

import threading
import time


class FailureCounter:
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._data: dict[str, tuple[float, int]] = {}

    def add(self, key: str, window: int) -> int:
        """Регистрирует неудачу и возвращает число неудач в текущем окне."""
        now = self._clock()
        with self._lock:
            start, count = self._data.get(key, (now, 0))
            if now - start >= window:
                start, count = now, 0
            count += 1
            self._data[key] = (start, count)
            return count

    def count(self, key: str, window: int) -> int:
        now = self._clock()
        with self._lock:
            start, count = self._data.get(key, (now, 0))
            return 0 if now - start >= window else count

    def retry_after(self, key: str, window: int) -> int:
        """Сколько секунд осталось до конца окна (минимум 1)."""
        now = self._clock()
        with self._lock:
            start, _ = self._data.get(key, (now, 0))
            return max(1, int(window - (now - start)))

    def clear(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._data.clear()
