import pandas as pd
import numpy as np
import os

# Path logic to stay at project root
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW_DATA_PATH = os.path.join(BASE_DIR, "data", "raw", "cms_alabama_api.csv")
PROCESSED_DATA_PATH = os.path.join(BASE_DIR, "data", "processed", "cms_alabama_clean.parquet")

def clean_data():
    if not os.path.exists(RAW_DATA_PATH):
        print(f"Raw data not found at {RAW_DATA_PATH}")
        return

    print("Initiating data cleaning pipeline...")
    df = pd.read_csv(RAW_DATA_PATH)

    # Map CMS column names to standardized identifiers
    column_map = {
        'Rndrng_NPI': 'npi',
        'Rndrng_Prvdr_Type': 'specialty',
        'Rndrng_Prvdr_City': 'city',
        'HCPCS_Cd': 'hcpcs_code',
        'Tot_Srvcs': 'service_count',
        'Avg_Mdcr_Pymt_Amt': 'avg_medicare_payment',
        'Avg_Sbmtd_Chrg': 'avg_submitted_charge'
    }
    
    # Select required columns and apply standardized naming convention
    df = df[column_map.keys()].rename(columns=column_map)

    # Convert numeric columns to appropriate data types
    numeric_cols = ['service_count', 'avg_medicare_payment', 'avg_submitted_charge']
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce')

    # Remove records with missing critical identifiers or payment information
    initial_count = len(df)
    df = df.dropna(subset=['npi', 'avg_medicare_payment'])
    
    # Standardize NPI format to 10-digit string representation
    df['npi'] = df['npi'].astype(float).astype(int).astype(str)

    # Filter for statistically significant service volumes
    # CMS suppresses data below 11 services for privacy compliance
    df = df[df['service_count'] >= 11]

    # Create the processed directory if it doesn't exist
    os.makedirs(os.path.dirname(PROCESSED_DATA_PATH), exist_ok=True)

    # 6. Export processed dataset in columnar format for efficient analysis
    df.to_parquet(PROCESSED_DATA_PATH, index=False)
    
    print(f"Data cleaning completed successfully.")
    print(f"Removed {initial_count - len(df)} records failing quality validation.")
    print(f"Final Cleaned Record Count: {len(df)}")
    print(f"Saved to: {PROCESSED_DATA_PATH}")

if __name__ == "__main__":
    clean_data()