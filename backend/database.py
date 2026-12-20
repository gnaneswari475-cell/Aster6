import sqlite3
from contextlib import contextmanager

from backend.config import DATABASE_PATH


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def get_db():
    connection = get_connection()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db():
    with get_db() as connection:
        connection.executescript("""
        CREATE TABLE IF NOT EXISTS hazards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hazard_type TEXT NOT NULL,
            detection_confidence REAL NOT NULL,
            severity TEXT NOT NULL,
            risk_score REAL NOT NULL,
            risk_category TEXT NOT NULL,
            latitude REAL,
            longitude REAL,
            location_source TEXT NOT NULL DEFAULT 'unavailable',
            gps_accuracy_m REAL,
            video_timestamp_seconds REAL,
            explanation TEXT,
            report_status TEXT NOT NULL DEFAULT 'PENDING',
            detected_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS traffic_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vehicle_type TEXT,
            event_type TEXT,
            latitude REAL,
            longitude REAL,
            location_source TEXT DEFAULT 'unavailable',
            detected_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS pedestrian_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT,
            latitude REAL,
            longitude REAL,
            location_source TEXT DEFAULT 'unavailable',
            detected_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS processing_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'QUEUED',
            frames_processed INTEGER NOT NULL DEFAULT 0,
            detection_count INTEGER NOT NULL DEFAULT 0,
            error_message TEXT,
            created_at TEXT NOT NULL,
            completed_at TEXT
        );

        CREATE TABLE IF NOT EXISTS road_segments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            segment_name TEXT,
            start_latitude REAL,
            start_longitude REAL,
            end_latitude REAL,
            end_longitude REAL,
            risk_score REAL DEFAULT 0,
            risk_category TEXT DEFAULT 'LOW',
            updated_at TEXT
        );

                CREATE TABLE IF NOT EXISTS ai_processing_batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_video TEXT NOT NULL,
            total_frames INTEGER NOT NULL,
            total_detections INTEGER NOT NULL,
            unique_hazards INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS ai_hazard_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            tracker_id INTEGER NOT NULL,
            hazard_type TEXT NOT NULL,
            detection_confidence REAL NOT NULL,
            severity TEXT NOT NULL,
            dominant_severity TEXT NOT NULL,
            severity_observations TEXT NOT NULL,
            first_detected_frame INTEGER NOT NULL,
            last_detected_frame INTEGER NOT NULL,
            latitude REAL,
            longitude REAL,
            location_source TEXT NOT NULL DEFAULT 'unavailable',

            FOREIGN KEY (batch_id)
                REFERENCES ai_processing_batches(id)
                ON DELETE CASCADE,

            UNIQUE (batch_id, tracker_id)
        );

        CREATE INDEX IF NOT EXISTS idx_ai_hazards_batch
        ON ai_hazard_records(batch_id);

        CREATE INDEX IF NOT EXISTS idx_ai_hazards_severity
        ON ai_hazard_records(severity);

        CREATE INDEX IF NOT EXISTS idx_hazards_detected_at
        ON hazards(detected_at);

        CREATE INDEX IF NOT EXISTS idx_hazards_severity
        ON hazards(severity);

        CREATE INDEX IF NOT EXISTS idx_hazards_location
        ON hazards(latitude, longitude);
        """)


def database_is_available():
    try:
        with get_db() as connection:
            connection.execute("SELECT 1").fetchone()
        return True
    except sqlite3.Error:
        return False
