# Provide Prioritization

End-to-end pipeline for CMS provider risk scoring and intervention prioritization:

## Purpose

Healthcare fraud and billing errors cost billions annually. This toolkit benchmarks providers against their specialty peers to flag high-risk outliers, so audit and outreach resources focus where they matter most.

- **ingest**: fetch CMS provider data and store raw CSV
- **clean**: standardize, filter, and write Parquet
- **features**: engineer provider-level metrics and risk z-scores with stability guards
- **policy**: assign intervention tiers/reason codes and export a priority queue CSV

## Quickstart

```bash
python -m venv venv
venv/Scripts/activate  # Windows PowerShell/CMD
pip install -r requirements.txt

# 1) Fetch data
python src/utils/ingest.py

# 2) Clean data
python src/utils/clean.py

# 3) Engineer features
python src/utils/features.py

# 4) Run policy engine
python src/utils/policy.py
```

Outputs:
- Raw: data/raw/cms_alabama_api.csv
- Clean: data/processed/cms_alabama_clean.parquet
- Features: data/processed/provider_features.parquet
- Priority queue: outputs/priority_queue.csv

## Tests

```bash
pytest -q
```

## Configuration

Key thresholds are in the scripts today:
- features: MIN_SPECIALTY_SIZE, STD_FLOOR, Z_CAP
- policy: TIER_1_THRESHOLD, TIER_2_THRESHOLD, HIGH_DIVERSITY_THRESHOLD

Future improvement: move these into a shared config (YAML/TOML) and expose via CLI flags.

## Project Structure

- src/utils/ingest.py — CMS API fetch
- src/utils/clean.py — data cleaning and Parquet export
- src/utils/features.py — feature engineering and risk scoring
- src/utils/policy.py — tiering, reason codes, and queue export
- tests/test_logic.py — integration-style tests for feature and policy flows

## Notes

- Ingest requires a valid CMS dataset ID; update in src/utils/ingest.py if the API changes.
- Cleaning expects the ingested CSV schema (see column_map in clean.py).
- Feature z-scores are stabilized with minimum specialty size, std floor, and a cap to prevent blow-ups.
- Policy assigns both tiers and reason codes to aid explainability.
