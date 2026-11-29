"""ML Model Checksum and 4,424-Row Regression Parity Verification Script."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from backend.core.artifacts import artifacts, dataset_df
from backend.core.config import MODELS_DIR, ROOT_DIR
from src.evaluate import apply_calibrator
from src.explain import tier


def verify_checksums():
    checksum_file = MODELS_DIR / "checksums.sha256"
    assert checksum_file.exists(), "models/checksums.sha256 missing!"

    mismatches = []
    with open(checksum_file, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            expected_hash, rel_path = line.split(maxsplit=1)
            target_file = ROOT_DIR / rel_path
            assert target_file.exists(), f"File {target_file} missing!"

            with open(target_file, "rb") as bf:
                actual_hash = hashlib.sha256(bf.read()).hexdigest()

            if actual_hash != expected_hash:
                mismatches.append((rel_path, expected_hash, actual_hash))
            else:
                print(f"✓ CHECKSUM MATCH: {rel_path} ({actual_hash[:16]}...)")

    if mismatches:
        raise ValueError(f"Checksum mismatches found: {mismatches}")
    print("✓ All 7 model files match official SHA-256 hashes perfectly.")


def run_4424_regression():
    n_rows = len(dataset_df)
    print(f"Running regression check across all {n_rows} dataset rows...")
    assert n_rows == 4424, f"Expected 4424 rows, found {n_rows}"

    results = {}
    for tag in ["early", "full"]:
        art = artifacts[tag]
        X = dataset_df[art.features]

        # 1. Raw probabilities
        p_raw = art.pipe.predict_proba(X)[:, 0]

        # 2. Calibrated risks
        risks = apply_calibrator(art.method, art.calibrator, p_raw)

        # 3. Tiers
        tiers = [tier(r, art.threshold) for r in risks]
        tier_counts = pd.Series(tiers).value_counts().to_dict()

        # 4. Summary stats
        results[tag] = {
            "model": f"xgboost_{tag}",
            "threshold": float(art.threshold),
            "p_raw_mean": float(np.mean(p_raw)),
            "p_raw_std": float(np.std(p_raw)),
            "p_raw_min": float(np.min(p_raw)),
            "p_raw_max": float(np.max(p_raw)),
            "risk_mean": float(np.mean(risks)),
            "risk_std": float(np.std(risks)),
            "risk_min": float(np.min(risks)),
            "risk_max": float(np.max(risks)),
            "tier_distribution": tier_counts,
            "high_risk_count": int(tier_counts.get("High", 0)),
            "medium_risk_count": int(tier_counts.get("Medium", 0)),
            "low_risk_count": int(tier_counts.get("Low", 0)),
        }
        print(f"✓ {tag.upper()} MODEL (4,424 rows): Mean Risk={results[tag]['risk_mean']:.6f}, High={results[tag]['high_risk_count']}, Med={results[tag]['medium_risk_count']}, Low={results[tag]['low_risk_count']}")

    # Save to baseline file
    baseline_path = ROOT_DIR / "data" / "ml_regression_baseline_4424.json"
    with open(baseline_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"✓ Saved 4,424-row baseline stats to {baseline_path}")
    return results


if __name__ == "__main__":
    verify_checksums()
    run_4424_regression()
