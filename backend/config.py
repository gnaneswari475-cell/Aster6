import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_PATH = Path(
    os.getenv("ASTER6_DB_PATH", str(DATA_DIR / "aster6.db"))
)

UPLOAD_DIR = PROJECT_ROOT / "uploaded_videos"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_BYTES = 200 * 1024 * 1024

ALLOWED_VIDEO_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".avi",
    ".mkv"
}

APP_NAME = "Aster6 Road Intelligence API"
APP_VERSION = "2.0.0"
