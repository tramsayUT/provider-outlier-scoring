import requests
import pandas as pd
import os
import time

# Dataset: Medicare Physician & Other Practitioners - by Provider and Service
# Note: CMS Dataset IDs can change by year. 
# This is the 2022 dataset ID (example).
DATASET_ID = "92396110-2aed-4d63-a6a2-5d6207d46a29"
BASE_URL = f"https://data.cms.gov/data-api/v1/dataset/{DATASET_ID}/data"
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW_DATA_PATH = os.path.join(BASE_DIR, "data", "raw", "cms_alabama_api.csv")

def fetch_data(limit=5000):
    """
    Fetches provider data from CMS API using SODA filtering.
    """
    all_records = []
    offset = 0
    
    print("Starting API Ingestion.")

    os.makedirs(os.path.dirname(RAW_DATA_PATH), exist_ok=True)

    while True:
        # The new API uses "filter[COLUMN_NAME]" and "size"/"offset"
        params = {
            "filter[Rndrng_Prvdr_State_Abrvtn]": "AL",
            "size": limit,
            "offset": offset
        }
        
        try:
            response = requests.get(BASE_URL, params=params)
            response.raise_for_status()
            data = response.json()
            
            if not data or len(data) == 0:
                break
                
            all_records.extend(data)
            print(f"Fetched {len(all_records)} records (Offset: {offset})...")
            
            # If we got less than the 'limit', we've hit the end of the data
            if len(data) < limit:
                break
                
            offset += limit
            time.sleep(0.2) # Be nice to the API
            
        except requests.exceptions.RequestException as e:
            print(f"Error fetching data: {e}")
            break

    if all_records:
        df = pd.DataFrame(all_records)
        df.to_csv(RAW_DATA_PATH, index=False)
        print(f"\nSuccess! Saved {len(df)} records to {RAW_DATA_PATH}")
    else:
        print("No records found. Double-check column names.")
    
    
if __name__ == "__main__":
    # Ensure directory exists
    os.makedirs("data/raw", exist_ok=True)
    fetch_data()