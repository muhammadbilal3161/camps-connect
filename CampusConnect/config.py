
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DATABASE = BASE_DIR / "campusconnect.db"

SECRET_KEY = "change-this-to-a-long-random-secret"
