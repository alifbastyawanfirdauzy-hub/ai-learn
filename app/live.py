from __future__ import annotations
import threading
from dataclasses import asdict
from typing import Any

class SessionControl:
    def __init__(self):
        self._stops: dict[str, threading.Event] = {}
        self._lock = threading.Lock()

    def register(self, session_id: str) -> threading.Event:
        with self._lock:
            ev=threading.Event(); self._stops[session_id]=ev; return ev

    def stop(self, session_id: str) -> bool:
        with self._lock:
            ev=self._stops.get(session_id)
            if not ev: return False
            ev.set(); return True

    def remove(self, session_id: str) -> None:
        with self._lock: self._stops.pop(session_id, None)

controls=SessionControl()
