import os
import sys
from pathlib import Path

import pandas as pd
import pytest

# Ensure project root is on sys.path for src imports
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import src.utils.features as features
import src.utils.policy as policy


def _configure_features_paths(base_dir: Path):
    """Point features.py paths to an isolated temp directory."""
    features.BASE_DIR = str(base_dir)
    features.PROCESSED_DATA_PATH = os.path.join(base_dir, "data", "processed", "cms_alabama_clean.parquet")
    features.FEATURES_DATA_PATH = os.path.join(base_dir, "data", "processed", "provider_features.parquet")
    Path(features.PROCESSED_DATA_PATH).parent.mkdir(parents=True, exist_ok=True)


def _configure_policy_paths(base_dir: Path):
    """Point policy.py paths to an isolated temp directory."""
    policy.BASE_DIR = str(base_dir)
    policy.INPUT_PATH = os.path.join(base_dir, "data", "processed", "provider_features.parquet")
    policy.OUTPUT_PATH = os.path.join(base_dir, "outputs", "priority_queue.csv")
    Path(policy.INPUT_PATH).parent.mkdir(parents=True, exist_ok=True)


def test_engineer_features_end_to_end(tmp_path):
    """Runs feature engineering on synthetic data and validates stability guards."""
    base_dir = tmp_path
    _configure_features_paths(base_dir)

    # Force a tight cap to guarantee clipping is exercised in this test
    original_cap = features.Z_CAP
    features.Z_CAP = 2.0

    # Synthetic cleaned data: one large specialty with an outlier, one undersized specialty
    rows = [
        # Large specialty (meets min size)
        {"npi": f"L{i}", "specialty": "SpecLarge", "hcpcs_code": "111", "service_count": 10, "avg_medicare_payment": 100.0}
        for i in range(1, 6)
    ] + [
        # Extreme outlier to trigger z-score cap
        {"npi": "LOUT", "specialty": "SpecLarge", "hcpcs_code": "222", "service_count": 100, "avg_medicare_payment": 20000.0}
    ] + [
        # Undersized specialty (below min size)
        {"npi": f"S{i}", "specialty": "SpecSmall", "hcpcs_code": "333", "service_count": 8, "avg_medicare_payment": 300.0}
        for i in range(1, 4)
    ]

    df = pd.DataFrame(rows)
    Path(features.PROCESSED_DATA_PATH).parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(features.PROCESSED_DATA_PATH, index=False)

    try:
        features.engineer_features()

        assert Path(features.FEATURES_DATA_PATH).exists()
        feat = pd.read_parquet(features.FEATURES_DATA_PATH)

        expected_cols = {"npi", "specialty", "total_services", "total_payment", "unique_hcpcs", "risk_z_score"}
        assert set(feat.columns) == expected_cols

        # Z-scores are capped and non-NaN
        assert feat["risk_z_score"].max() <= features.Z_CAP + 1e-9
        assert feat["risk_z_score"].notna().all()

        # Undersized specialty should default to zero risk due to min specialty size guard
        small_spec_scores = feat[feat["specialty"] == "SpecSmall"]["risk_z_score"]
        assert (small_spec_scores == 0).all()

        # Outlier in the large specialty should be capped at Z_CAP
        outlier_score = feat[feat["npi"] == "LOUT"]["risk_z_score"].iloc[0]
        assert pytest.approx(outlier_score, rel=0, abs=1e-6) == features.Z_CAP
    finally:
        # Restore cap to avoid side effects on other tests
        features.Z_CAP = original_cap


def test_policy_end_to_end(tmp_path):
    """Runs policy engine on synthetic features and checks tiers, reasons, and ordering."""
    base_dir = tmp_path
    _configure_policy_paths(base_dir)

    data = pd.DataFrame(
        [
            {"npi": "X", "specialty": "Cardiology", "total_services": 10, "total_payment": 1000, "unique_hcpcs": 10, "risk_z_score": 6.0},
            {"npi": "Y", "specialty": "Cardiology", "total_services": 12, "total_payment": 1200, "unique_hcpcs": 60, "risk_z_score": 3.0},
            {"npi": "Z", "specialty": "Cardiology", "total_services": 8, "total_payment": 800, "unique_hcpcs": 5, "risk_z_score": 1.0},
        ]
    )

    Path(policy.INPUT_PATH).parent.mkdir(parents=True, exist_ok=True)
    data.to_parquet(policy.INPUT_PATH, index=False)

    policy.run_policy_engine()

    output_path = Path(policy.OUTPUT_PATH)
    assert output_path.exists()

    queue = pd.read_csv(output_path)

    # Sorted descending by risk
    assert queue["risk_z_score"].is_monotonic_decreasing

    tiers = dict(zip(queue["npi"], queue["intervention_category"]))
    assert tiers["X"] == "Tier 1: Immediate Audit"
    assert tiers["Y"] == "Tier 2: Educational Outreach"
    assert tiers["Z"] == "Tier 3: Baseline Monitoring"

    reasons = dict(zip(queue["npi"], queue["reason_code"]))
    assert reasons["X"] == "HIGH_PAYMENT_OUTLIER"
    # Y should be marked for procedural diversity even though it also exceeds the payment threshold
    assert reasons["Y"] == "HIGH_PROCEDURAL_DIVERSITY"
    assert reasons["Z"] == "NORMAL_VARIANCE"