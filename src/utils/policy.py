import pandas as pd
import os

# Configuration: Risk thresholds and file paths
TIER_1_THRESHOLD = 5.0  # Risk score threshold for immediate audit trigger
TIER_2_THRESHOLD = 2.0  # Risk score threshold for educational outreach
HIGH_DIVERSITY_THRESHOLD = 50  # Unique HCPCS code threshold for high procedural diversity

# Path resolution relative to script location (src/utils/policy.py)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INPUT_PATH = os.path.join(BASE_DIR, "data", "processed", "provider_features.parquet")
OUTPUT_PATH = os.path.join(BASE_DIR, "outputs", "priority_queue.csv")

def run_policy_engine():
    """
    Applies regulatory policy logic to provider features and generates
    a prioritized intervention queue.
    """
    if not os.path.exists(INPUT_PATH):
        print(f"Error: Feature file not found at {INPUT_PATH}")
        return

    # Load engineered features
    df = pd.read_parquet(INPUT_PATH)

    # Risk stratification: assign providers to intervention tiers based on z-score
    df['intervention_category'] = 'Tier 3: Baseline Monitoring'
    df.loc[df['risk_z_score'] > TIER_2_THRESHOLD, 'intervention_category'] = 'Tier 2: Educational Outreach'
    df.loc[df['risk_z_score'] > TIER_1_THRESHOLD, 'intervention_category'] = 'Tier 1: Immediate Audit'

    # Assign reason codes to support policy decision rationale
    df['reason_code'] = 'NORMAL_VARIANCE'
    
    # Identify providers with anomalous payment patterns vs. specialty peers
    df.loc[df['risk_z_score'] > TIER_2_THRESHOLD, 'reason_code'] = 'HIGH_PAYMENT_OUTLIER'
    
    # Identify providers with high procedural code diversity
    df.loc[df['unique_hcpcs'] > HIGH_DIVERSITY_THRESHOLD, 'reason_code'] = 'HIGH_PROCEDURAL_DIVERSITY'

    # Sort providers by risk score descending to prioritize highest-impact interventions
    priority_queue = df.sort_values(by='risk_z_score', ascending=False)

    # Export intervention queue for downstream policy execution
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    priority_queue.to_csv(OUTPUT_PATH, index=False)
    
    # Log summary statistics
    t1_count = len(df[df['intervention_category'] == 'Tier 1: Immediate Audit'])
    print(f"Policy engine execution complete.")
    print(f"Tier 1 providers identified: {t1_count}")
    print(f"Priority queue exported to: {OUTPUT_PATH}")

if __name__ == "__main__":
    run_policy_engine()