"""Application configuration and settings."""
import os
from pathlib import Path
from typing import List

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
MODELS_DIR = ROOT_DIR / "models"
DATA_PATH = ROOT_DIR / "data" / "data.csv"
REPORTS_DIR = ROOT_DIR / "reports"

ENVIRONMENT = os.getenv("ENVIRONMENT", "development").lower()
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", 8000))

# CORS settings
CORS_ORIGINS_STR = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
CORS_ORIGINS: List[str] = [o.strip() for o in CORS_ORIGINS_STR.split(",") if o.strip()]

# Matplotlib cache
MPL_DIR = os.getenv("MPLCONFIGDIR", "/tmp/matplotlib")
os.environ["MPLCONFIGDIR"] = MPL_DIR
