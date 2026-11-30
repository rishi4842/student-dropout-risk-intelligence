#!/usr/bin/env python3
"""Point-in-time database snapshot backup utility for institutional retention database."""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.core.config import ROOT_DIR
from backend.db.session import DATABASE_URL


def compute_sha256(filepath: Path) -> str:
    """Compute SHA-256 digest of a file."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def backup_database(dest_dir: Path = None) -> Path:
    """Create an atomic point-in-time snapshot of the database."""
    if dest_dir is None:
        dest_dir = ROOT_DIR / "backups"
    dest_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")

    # Determine backend type
    if DATABASE_URL.startswith("sqlite"):
        db_path_str = DATABASE_URL.replace("sqlite:///", "")
        db_path = Path(db_path_str)
        if not db_path.is_absolute():
            db_path = ROOT_DIR / db_path

        if not db_path.exists():
            raise FileNotFoundError(f"Database file not found at {db_path}")

        dest_file = dest_dir / f"retention_backup_{timestamp}.db"

        # Use SQLite online backup API for ACID transaction consistency
        src_conn = sqlite3.connect(str(db_path))
        dest_conn = sqlite3.connect(str(dest_file))
        try:
            with dest_conn:
                src_conn.backup(dest_conn, pages=100)
        finally:
            dest_conn.close()
            src_conn.close()

        # Gather table tallies
        verify_conn = sqlite3.connect(str(dest_file))
        cur = verify_conn.cursor()
        cur.execute("SELECT COUNT(*) FROM students")
        student_count = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM users")
        user_count = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM risk_predictions")
        pred_count = cur.fetchone()[0]
        verify_conn.close()

        sha256 = compute_sha256(dest_file)
        manifest = {
            "timestamp": timestamp,
            "backup_file": dest_file.name,
            "sha256": sha256,
            "engine": "sqlite",
            "counts": {
                "students": student_count,
                "users": user_count,
                "risk_predictions": pred_count
            }
        }
        manifest_file = dest_dir / f"retention_backup_{timestamp}.manifest.json"
        with open(manifest_file, "w") as f:
            json.dump(manifest, f, indent=2)

        print(f"✓ Backup created successfully: {dest_file}")
        print(f"  SHA-256: {sha256}")
        print(f"  Students: {student_count} | Users: {user_count} | Predictions: {pred_count}")
        print(f"  Manifest: {manifest_file}")
        return dest_file

    elif DATABASE_URL.startswith("postgresql"):
        dest_file = dest_dir / f"retention_backup_{timestamp}.sql"
        print(f"Running pg_dump for PostgreSQL: {dest_file}")
        cmd = f"pg_dump {DATABASE_URL} -f {dest_file}"
        res = os.system(cmd)
        if res != 0:
            raise RuntimeError(f"pg_dump failed with exit code {res}")
        sha256 = compute_sha256(dest_file)
        print(f"✓ PostgreSQL backup completed: {dest_file} (SHA256: {sha256})")
        return dest_file
    else:
        raise ValueError(f"Unsupported database scheme in DATABASE_URL: {DATABASE_URL}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Institutional Retention Database Backup Utility")
    parser.add_argument("--dest", type=str, default=None, help="Target directory for backup")
    args = parser.parse_args()

    target_dir = Path(args.dest) if args.dest else None
    backup_database(target_dir)
