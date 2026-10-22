"""AIRWAVE AI - Configuration and Application Settings
"""

from pathlib import Path
import os
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)
DATA_DIR = BASE_DIR / "data"
RECORDINGS_DIR = BASE_DIR / "recordings"
MODELS_DIR = BASE_DIR / "models"
FRONTEND_DIR = BASE_DIR / "frontend"

DATA_DIR.mkdir(parents=True, exist_ok=True)
RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)

class Settings:
    # Server configuration
    HOST: str = os.getenv("AIRWAVE_HOST", "127.0.0.1")
    PORT: int = int(os.getenv("AIRWAVE_PORT", "8000"))
    DEBUG: bool = os.getenv("AIRWAVE_DEBUG", "false").lower() == "true"
    
    # Camera settings
    CAMERA_INDEX: int = int(os.getenv("AIRWAVE_CAMERA_INDEX", "0"))
    CAMERA_WIDTH: int = 640
    CAMERA_HEIGHT: int = 480
    CAMERA_FPS: int = 30
    MIRROR_CAMERA: bool = True
    
    # MediaPipe Hand Tracking
    MODEL_PATH: str = str(MODELS_DIR / "hand_landmarker.task")
    NUM_HANDS: int = 2
    MIN_DETECTION_CONFIDENCE: float = 0.45
    MIN_TRACKING_CONFIDENCE: float = 0.45
    
    # Audio settings
    AUDIO_SAMPLE_RATE: int = 44100
    AUDIO_BUFFER_SIZE: int = 512
    AUDIO_CHANNELS: int = 2
    MASTER_VOLUME: float = 0.8
    
    # SQLite Database
    DATABASE_PATH: str = str(DATA_DIR / "airwave.db")
    
    # Gemini API Key (AI sample generation)
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    AI_SAMPLES_PROVIDER: str = os.getenv("AI_SAMPLES_PROVIDER", "gemini").strip().lower()
    AI_SAMPLES_FALLBACK_PROVIDER: str = os.getenv("AI_SAMPLES_FALLBACK_PROVIDER", "openai").strip().lower()

settings = Settings()
