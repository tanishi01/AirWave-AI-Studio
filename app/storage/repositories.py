"""AIRWAVE AI - Storage: Repositories & Data Access Layer

Provides clean data operations for recordings, calibration profiles,
presets, and VisionLab experimental gesture datasets.
"""

from typing import List, Dict, Any, Optional
import json
import time

from app.storage.database import get_db_connection


class RecordingRepository:
    """CRUD operations for performance recordings."""

    @staticmethod
    def save(recording_data: Dict[str, Any]) -> str:
        conn = get_db_connection()
        cursor = conn.cursor()
        rec_id = recording_data["id"]
        events_json = json.dumps(recording_data.get("events", []))

        cursor.execute("""
            INSERT OR REPLACE INTO recordings 
            (id, name, instrument, duration, event_count, events_json, midi_path, wav_path, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            rec_id,
            recording_data.get("name", "Untitled Performance"),
            recording_data.get("instrument", "piano"),
            recording_data.get("duration", 0.0),
            recording_data.get("event_count", len(recording_data.get("events", []))),
            events_json,
            recording_data.get("midi_path", ""),
            recording_data.get("wav_path", ""),
            recording_data.get("created_at", time.strftime("%Y-%m-%d %H:%M:%S")),
        ))
        conn.commit()
        conn.close()
        return rec_id

    @staticmethod
    def get_all() -> List[Dict[str, Any]]:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, instrument, duration, event_count, midi_path, wav_path, created_at FROM recordings ORDER BY created_at DESC;")
        rows = cursor.fetchall()
        recordings = [dict(r) for r in rows]
        conn.close()
        return recordings

    @staticmethod
    def get_by_id(rec_id: str) -> Optional[Dict[str, Any]]:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM recordings WHERE id = ?;", (rec_id,))
        row = cursor.fetchone()
        conn.close()
        if not row:
            return None
        data = dict(row)
        data["events"] = json.loads(data["events_json"])
        del data["events_json"]
        return data

    @staticmethod
    def delete(rec_id: str) -> bool:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM recordings WHERE id = ?;", (rec_id,))
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return deleted

    @staticmethod
    def rename(rec_id: str, new_name: str) -> bool:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE recordings SET name = ? WHERE id = ?;", (new_name, rec_id))
        updated = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return updated


class CalibrationRepository:
    """Persistence for spatial interaction calibration."""

    @staticmethod
    def save(data: Dict[str, Any]) -> bool:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO calibration (id, data_json, updated_at)
            VALUES ('default', ?, ?);
        """, (json.dumps(data), time.strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def get() -> Optional[Dict[str, Any]]:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT data_json FROM calibration WHERE id = 'default';")
        row = cursor.fetchone()
        conn.close()
        if row:
            return json.loads(row["data_json"])
        return None


class GestureSampleRepository:
    """Storage for VisionLab labeled gesture samples."""

    @staticmethod
    def add_sample(gesture_label: str, landmarks: List[Dict[str, float]]) -> int:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO gesture_samples (gesture_label, landmarks_json, created_at)
            VALUES (?, ?, ?);
        """, (gesture_label, json.dumps(landmarks), time.strftime("%Y-%m-%d %H:%M:%S")))
        sample_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return sample_id

    @staticmethod
    def get_all() -> List[Dict[str, Any]]:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, gesture_label, landmarks_json, created_at FROM gesture_samples;")
        rows = cursor.fetchall()
        samples = []
        for r in rows:
            samples.append({
                "id": r["id"],
                "gesture_label": r["gesture_label"],
                "landmarks": json.loads(r["landmarks_json"]),
                "created_at": r["created_at"],
            })
        conn.close()
        return samples

    @staticmethod
    def clear():
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM gesture_samples;")
        conn.commit()
        conn.close()
