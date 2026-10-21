"""AIRWAVE AI - Vision: Camera Capture and Frame Management

Provides threaded webcam capture, device discovery, permission and fallback handling,
mirrored display, and simulated hand movement fallback for test environments.
"""

import cv2
import numpy as np
import time
import threading
from typing import Optional, Tuple, Dict, Any, List
from app.config import settings


class CameraManager:
    """Manages OpenCV webcam acquisition with thread-safe access and synthetic fallback."""

    def __init__(
        self,
        camera_index: int = 0,
        width: int = 640,
        height: int = 480,
        fps: int = 30,
        mirrored: bool = True,
    ):
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.target_fps = fps
        self.mirrored = mirrored

        self.cap: Optional[cv2.VideoCapture] = None
        self.is_running = False
        self.is_real_camera = False
        self.current_frame: Optional[np.ndarray] = None
        self.lock = threading.Lock()
        self.thread: Optional[threading.Thread] = None

        self.fps_counter = 0
        self.fps_start_time = time.time()
        self.current_fps = 0.0

        # Simulated hand generator state (used if no physical webcam is found)
        self.sim_t = 0.0

    def start(self) -> bool:
        """Start the camera capture loop in a background thread."""
        if self.is_running:
            return True

        self._init_camera()
        self.is_running = True
        self.thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.thread.start()
        return True

    def _init_camera(self):
        # Try configured index first, then fallbacks 0 and 1
        candidate_indices = [self.camera_index]
        if 0 not in candidate_indices:
            candidate_indices.append(0)
        if 1 not in candidate_indices:
            candidate_indices.append(1)

        for idx in candidate_indices:
            # Try DirectShow first, then default backend
            for backend in [cv2.CAP_DSHOW, cv2.CAP_ANY]:
                try:
                    cap = cv2.VideoCapture(idx, backend)
                    if cap.isOpened():
                        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                        cap.set(cv2.CAP_PROP_FPS, self.target_fps)
                        ret, frame = cap.read()
                        if ret and frame is not None and frame.size > 0:
                            self.cap = cap
                            self.camera_index = idx
                            self.is_real_camera = True
                            print(f"[CameraManager] Real camera opened successfully on index {idx} (backend={backend}).")
                            return
                        cap.release()
                except Exception as e:
                    print(f"[CameraManager] Camera check exception on index {idx}: {e}")

        # Fallback to synthetic camera if real camera fails or is unavailable
        self.is_real_camera = False
        if self.cap:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None
        print("[CameraManager] Hardware camera not available. Running in interactive synthetic camera mode.")

    def _capture_loop(self):
        """Continuously grab frames in background thread."""
        frame_interval = 1.0 / max(1, self.target_fps)

        while self.is_running:
            loop_start = time.time()

            if self.is_real_camera and self.cap and self.cap.isOpened():
                ret, frame = self.cap.read()
                if ret and frame is not None:
                    if self.mirrored:
                        frame = cv2.flip(frame, 1)
                    with self.lock:
                        self.current_frame = frame
                else:
                    # Temporary read glitch or disconnect
                    time.sleep(0.01)
            else:
                # Generate synthetic test frame with dark studio grid
                synth_frame = self._generate_synthetic_frame()
                with self.lock:
                    self.current_frame = synth_frame

            # Update FPS tracking
            self.fps_counter += 1
            elapsed = time.time() - self.fps_start_time
            if elapsed >= 1.0:
                self.current_fps = round(self.fps_counter / elapsed, 1)
                self.fps_counter = 0
                self.fps_start_time = time.time()

            sleep_time = frame_interval - (time.time() - loop_start)
            if sleep_time > 0:
                time.sleep(sleep_time)

    def _generate_synthetic_frame(self) -> np.ndarray:
        """Create a futuristic dark studio backdrop with animated demonstration hand."""
        self.sim_t += 0.04
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)

        # Subtle dark graphite gradient
        frame[:, :] = (18, 19, 28)

        # Grid lines
        grid_color = (35, 38, 55)
        for x in range(0, self.width, 40):
            cv2.line(frame, (x, 0), (x, self.height), grid_color, 1)
        for y in range(0, self.height, 40):
            cv2.line(frame, (0, y), (self.width, y), grid_color, 1)

        # Status text
        status_text = "AIRWAVE AI - SYNTHETIC VISION MODE (WAITING FOR WEBCAM / READY)"
        cv2.putText(frame, status_text, (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 245, 212), 1, cv2.LINE_AA)

        # Draw a simulated stylized hand moving smoothly across the screen
        cx = int(self.width * (0.5 + 0.3 * np.sin(self.sim_t * 0.8)))
        cy = int(self.height * (0.5 + 0.15 * np.cos(self.sim_t * 1.2)))
        cv2.circle(frame, (cx, cy), 18, (212, 245, 0), -1, cv2.LINE_AA)
        cv2.circle(frame, (cx, cy), 24, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(frame, "SIMULATED HAND TARGET", (cx - 70, cy - 30), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1, cv2.LINE_AA)

        return frame

    def read(self) -> Tuple[bool, Optional[np.ndarray]]:
        """Retrieve the latest frame safely."""
        with self.lock:
            if self.current_frame is not None:
                return True, self.current_frame.copy()
            return False, None

    def get_status(self) -> Dict[str, Any]:
        """Camera health and diagnostic telemetry."""
        return {
            "is_running": self.is_running,
            "is_real_camera": self.is_real_camera,
            "camera_index": self.camera_index,
            "fps": self.current_fps,
            "width": self.width,
            "height": self.height,
            "mirrored": self.mirrored,
        }

    def set_mirrored(self, mirrored: bool):
        self.mirrored = mirrored

    def set_camera_index(self, index: int):
        if index != self.camera_index:
            self.camera_index = index
            if self.is_running:
                self.stop()
                self.start()

    def reopen(self) -> bool:
        """Attempt to re-probe and open physical camera without killing thread."""
        with self.lock:
            if self.cap:
                try:
                    self.cap.release()
                except Exception:
                    pass
                self.cap = None
            self.is_real_camera = False
        self._init_camera()
        return self.is_real_camera

    def stop(self):
        """Release webcam and terminate capture thread."""
        self.is_running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.5)
        if self.cap:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None
        self.current_frame = None
        print("[CameraManager] Camera stopped and resources released.")
