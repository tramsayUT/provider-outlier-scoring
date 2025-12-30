import pandas as pd
import numpy as np
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROCESSED_DATA_PATH = os.path.join(BASE_DIR, "data", "processed", "cms_alabama_clean.parquet")
FEATURES_DATA_PATH = os.path.join(BASE_DIR, "data", "processed", "provider_features.parquet")
MIN_SPECIALTY_SIZE = 5
STD_FLOOR = 1e-3
Z_CAP = 10.0

def engineer_features():
    if not os.path.exists(PROCESSED_DATA_PATH):
        print("Cleaned data not found.")
        return

    print("Engineering provider-level features...")
    df = pd.read_parquet(PROCESSED_DATA_PATH)

    # Aggregate metrics at the provider (NPI) level
    # Capture total volume and payment contribution per provider
    provider_df = df.groupby(['npi', 'specialty']).agg(
        total_services=('service_count', 'sum'),
        total_payment=('avg_medicare_payment', lambda x: (x * df.loc[x.index, 'service_count']).sum()),
        unique_hcpcs=('hcpcs_code', 'nunique')
    ).reset_index()

    # Derive specialty-level benchmarks for peer comparison
    stats = (
        provider_df
        .groupby('specialty')['total_payment']
        .agg(['mean', 'std', 'size'])
        .reset_index()
    )
    stats.columns = ['specialty', 'specialty_avg_payment', 'specialty_std_payment', 'specialty_provider_count']

    # Merge benchmarks back to providers
    provider_df = provider_df.merge(stats, on='specialty', how='left')

    # Compute provider risk z-score with stability guards
    provider_df['adjusted_std'] = provider_df['specialty_std_payment']
    provider_df.loc[provider_df['specialty_provider_count'] < MIN_SPECIALTY_SIZE, 'adjusted_std'] = np.nan
    provider_df['adjusted_std'] = provider_df['adjusted_std'].clip(lower=STD_FLOOR)

    provider_df['risk_z_score'] = (
        (provider_df['total_payment'] - provider_df['specialty_avg_payment']) /
        provider_df['adjusted_std']
    )
    provider_df['risk_z_score'] = provider_df['risk_z_score'].fillna(0).clip(-Z_CAP, Z_CAP)

    # Retain only feature columns required for downstream scoring
    final_features = provider_df[[
        'npi', 'specialty', 'total_services', 
        'total_payment', 'unique_hcpcs', 'risk_z_score'
    ]]

    # Persist engineered features for modeling
    final_features.to_parquet(FEATURES_DATA_PATH, index=False)
    
    print("Success!")
    print(f"Features generated for {len(final_features)} unique providers.")
    print(f"Highest Risk Z-Score found: {final_features['risk_z_score'].max():.2f}")

if __name__ == "__main__":
    engineer_features()