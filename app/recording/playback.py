"""AIRWAVE AI - Recording: Playback Engine

Replays recorded performance events in real-time with variable tempo scaling,
looping, seeking, and section playback.
"""

from typing import List, Dict, Any, Optional, Callable
import time
import threading


class PlaybackEngine:
    """Dispatches recorded events chronologically with variable tempo scaling."""

    def __init__(self, event_callback: Optional[Callable[[Dict[str, Any]], None]] = None):
        self.event_callback = event_callback
        self.events: List[Dict[str, Any]] = []
        self.is_playing = False
        self.is_paused = False
        self.tempo_multiplier = 1.0  # 1.0 = normal, 1.5 = faster, 0.5 = slower
        self.current_time = 0.0
        self.duration = 0.0

        self.thread: Optional[threading.Thread] = None
        self.lock = threading.Lock()

    def load_session(self, events: List[Dict[str, Any]], duration: Optional[float] = None):
        """Load session events for playback."""
        with self.lock:
            self.stop()
            self.events = sorted(events, key=lambda e: e.get("timestamp", 0.0))
            if duration is not None:
                self.duration = duration
            elif self.events:
                self.duration = self.events[-1].get("timestamp", 0.0) + 1.0
            else:
                self.duration = 0.0
            self.current_time = 0.0

    def play(self, start_time: float = 0.0, tempo: float = 1.0):
        """Start or resume playback."""
        if self.is_playing and not self.is_paused:
            return

        self.tempo_multiplier = max(0.25, min(4.0, tempo))
        self.current_time = max(0.0, min(self.duration, start_time))
        self.is_playing = True
        self.is_paused = False

        self.thread = threading.Thread(target=self._playback_loop, daemon=True)
        self.thread.start()

    def pause(self):
        self.is_paused = True

    def resume(self):
        self.is_paused = False

    def stop(self):
        self.is_playing = False
        self.is_paused = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=0.5)
        self.current_time = 0.0

    def _playback_loop(self):
        """Background thread executing event timeline."""
        clock_start = time.time()
        start_offset = self.current_time

        # Find initial event index
        event_idx = 0
        while event_idx < len(self.events) and self.events[event_idx].get("timestamp", 0.0) < start_offset:
            event_idx += 1

        while self.is_playing:
            if self.is_paused:
                time.sleep(0.05)
                # Adjust clock start to account for pause duration
                clock_start = time.time() - (self.current_time - start_offset) / self.tempo_multiplier
                continue

            elapsed_real = time.time() - clock_start
            self.current_time = start_offset + elapsed_real * self.tempo_multiplier

            # Dispatch events up to current_time
            while event_idx < len(self.events):
                ev = self.events[event_idx]
                if ev.get("timestamp", 0.0) <= self.current_time:
                    if self.event_callback:
                        self.event_callback(ev)
                    event_idx += 1
                else:
                    break

            if self.current_time >= self.duration or event_idx >= len(self.events):
                # End of session
                self.is_playing = False
                break

            time.sleep(0.005)

    def get_status(self) -> Dict[str, Any]:
        return {
            "is_playing": self.is_playing,
            "is_paused": self.is_paused,
            "current_time": round(self.current_time, 2),
            "duration": round(self.duration, 2),
            "tempo_multiplier": self.tempo_multiplier,
            "event_count": len(self.events),
        }
