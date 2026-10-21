"""AIRWAVE AI - Storage: SQLite Database & Schema Manager

Manages the SQLite database schema for persistent recordings, sessions,
spatial calibration parameters, custom presets, and gesture samples.
"""

import sqlite3
from pathlib import Path
from app.config import settings


def get_db_connection() -> sqlite3.Connection:
    """Create and return a SQLite database connection with row dictionary access."""
    db_path = Path(settings.DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    """Initialize database tables and indexes."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Recordings table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS recordings (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        instrument TEXT NOT NULL,
        duration REAL NOT NULL,
        event_count INTEGER NOT NULL,
        events_json TEXT NOT NULL,
        midi_path TEXT,
        wav_path TEXT,
        created_at TEXT NOT NULL
    );
    """)

    # 2. Calibration settings table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS calibration (
        id TEXT PRIMARY KEY,
        data_json TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """)

    # 3. User presets table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS presets (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        instrument TEXT NOT NULL,
        config_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    """)

    # 4. VisionLab Gesture Training Samples table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS gesture_samples (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        gesture_label TEXT NOT NULL,
        landmarks_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    """)

    conn.commit()
    conn.close()
    print("[Database] SQLite database tables initialized.")
