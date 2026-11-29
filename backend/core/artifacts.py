"""Model artifacts loader and integrity verification."""
import hashlib
from typing import Dict

from backend.core.config import DATA_PATH, MODELS_DIR, ROOT_DIR
from src.pipeline import load_data
from src.predict import load_artifacts


def verify_model_checksums() -> bool:
    """Verify that all model files match their official SHA-256 checksums."""
    checksum_file = MODELS_DIR / "checksums.sha256"
    if not checksum_file.exists():
        return False

    with open(checksum_file, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            expected_hash, rel_path = line.split(maxsplit=1)
            target_path = ROOT_DIR / rel_path
            if not target_path.exists():
                return False

            hasher = hashlib.sha256()
            with open(target_path, "rb") as mf:
                while chunk := mf.read(65536):
                    hasher.update(chunk)
            if hasher.hexdigest() != expected_hash:
                return False
    return True


# Global cached artifacts
print("Loading model artifacts...")
artifacts = {
    "early": load_artifacts("xgboost", "early", ROOT_DIR),
    "full": load_artifacts("xgboost", "full", ROOT_DIR)
}
dataset_df = load_data(DATA_PATH)
base_dropout_rate = float((dataset_df["Target"] == "Dropout").mean())
print("Model artifacts and dataset loaded successfully.")
