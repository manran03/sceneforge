from __future__ import annotations

import logging
import threading
import time
from typing import Callable

from ytbot.pipeline import run_next_job
from ytbot.store import next_queued_job

log = logging.getLogger("ytbot")


class SerialQueueWorker:
    """Single-thread worker: one job at a time, never parallel."""

    def __init__(self, on_change: Callable[[], None] | None = None):
        self._on_change = on_change
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._busy = False
        self._lock = threading.Lock()

    @property
    def busy(self) -> bool:
        return self._busy

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="serial-queue", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=2)

    def kick(self) -> None:
        self._wake.set()

    def _notify(self) -> None:
        if self._on_change:
            try:
                self._on_change()
            except Exception:  # noqa: BLE001
                pass

    def _loop(self) -> None:
        while not self._stop.is_set():
            job = next_queued_job()
            if not job:
                self._wake.wait(timeout=2.0)
                self._wake.clear()
                continue
            with self._lock:
                self._busy = True
            self._notify()
            try:
                log.info("processing job %s", job["id"])
                run_next_job()
            except Exception as exc:  # noqa: BLE001
                log.exception("job failed: %s", exc)
            finally:
                with self._lock:
                    self._busy = False
                self._notify()
                time.sleep(0.2)


_worker: SerialQueueWorker | None = None


def get_worker(on_change: Callable[[], None] | None = None) -> SerialQueueWorker:
    global _worker
    if _worker is None:
        _worker = SerialQueueWorker(on_change=on_change)
    elif on_change and _worker._on_change is None:
        _worker._on_change = on_change
    return _worker
