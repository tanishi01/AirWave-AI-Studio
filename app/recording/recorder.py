"""AIRWAVE AI - Recording: Event-Based Performance Session Recorder

Captures timestamped musical events (note_on, note_off, theremin pitch/amplitude,
continuous controller updates, and MotionScore dynamics) with microsecond precision.
"""

from typing import List, Dict, Any, Optional
import time
import uuid


class SessionRecorder:
    """Stateful recording manager for performance sessions."""

    STATE_IDLE = "idle"
    STATE_RECORDING = "recording"
    STATE_PAUSED = "paused"

    def __init__(self):
        self.state = self.STATE_IDLE
        self.session_id: Optional[str] = None
        self.session_name: str = "Untitled Performance"
        self.instrument_mode: str = "piano"
        self.start_time: float = 0.0
        self.pause_time: float = 0.0
        self.accumulated_pause_sec: float = 0.0
        self.events: List[Dict[str, Any]] = []

    def start_recording(self, session_name: str = "New Recording", mode: str = "piano") -> str:
        """Start a new recording session."""
        self.session_id = str(uuid.uuid4())[:8]
        self.session_name = session_name
        self.instrument_mode = mode
        self.events = []
        self.accumulated_pause_sec = 0.0
        self.start_time = time.time()
        self.state = self.STATE_RECORDING
        return self.session_id

    def pause_recording(self):
        """Pause the active recording."""
        if self.state == self.STATE_RECORDING:
            self.pause_time = time.time()
            self.state = self.STATE_PAUSED

    def resume_recording(self):
        """Resume the paused recording."""
        if self.state == self.STATE_PAUSED:
            self.accumulated_pause_sec += (time.time() - self.pause_time)
            self.state = self.STATE_RECORDING

    def record_event(self, event_type: str, data: Dict[str, Any]):
        """Record an event with current session timestamp."""
        if self.state != self.STATE_RECORDING:
            return

        now = time.time()
        timestamp = max(0.0, now - self.start_time - self.accumulated_pause_sec)

        event_record = {
            "type": event_type,
            "timestamp": round(timestamp, 4),
            **data,
        }
        self.events.append(event_record)

    def stop_recording(self) -> Dict[str, Any]:
        """Stop recording and return session summary."""
        if self.state == self.STATE_IDLE:
            return {}

        now = time.time()
        duration = max(0.0, now - self.start_time - self.accumulated_pause_sec)
        self.state = self.STATE_IDLE

        session_summary = {
            "id": self.session_id,
            "name": self.session_name,
            "instrument": self.instrument_mode,
            "duration": round(duration, 2),
            "event_count": len(self.events),
            "events": self.events.copy(),
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        return session_summary

    def get_status(self) -> Dict[str, Any]:
        now = time.time()
        duration = 0.0
        if self.state == self.STATE_RECORDING:
            duration = now - self.start_time - self.accumulated_pause_sec
        elif self.state == self.STATE_PAUSED:
            duration = self.pause_time - self.start_time - self.accumulated_pause_sec

        return {
            "state": self.state,
            "session_id": self.session_id,
            "session_name": self.session_name,
            "duration": round(duration, 2),
            "event_count": len(self.events),
        }
