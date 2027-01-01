# Cloud Cost Anomaly Detection – Feature Engineering

## 1. Overview

This module performs feature engineering on the prepared AWS
and Azure daily cloud service cost dataset.

The objective is to calculate historical spending patterns,
daily cost variations, rolling statistics, and other
analytical features required for cloud cost anomaly detection.

## 2. Input Dataset

Source file:

data/processed/daily_service_cost_anomaly_dataset.parquet

Dataset statistics:

| Metric | Value |
|---|---:|
| Total records | 2,520 |
| Cloud providers | 2 |
| Service time series | 14 |
| Historical observations | 180 days |
| Start date | 2026-06-15 |
| End date | 2026-12-11 |

## 3. Feature Engineering

The following features were implemented using Python
and DuckDB window functions.

### Historical Cost Features

- Previous Day Cost
- Previous 7-Day Average Cost
- Previous 7-Day Standard Deviation

### Cost Variation Features

- Daily Cost Change
- Daily Cost Change Percentage
- Deviation from 7-Day Average
- Deviation from 7-Day Average Percentage
- Rolling Z-Score

### Calendar and Indicator Features

- Day of Week
- Weekend Indicator
- Negative Net Cost Indicator

## 4. Calculation Methodology

### Previous Day Cost

Uses the previous observation for the same cloud provider
and service.

### Seven-Day Moving Average

Calculates the average of the seven preceding observations.

The current day's cost is excluded from the calculation.

### Seven-Day Standard Deviation

Uses the sample standard deviation of the previous seven
observations to measure spending volatility.

### Daily Cost Change

Current Daily Cost - Previous Day Cost

### Daily Cost Change Percentage

((Current Cost - Previous Cost) / ABS(Previous Cost)) * 100

Percentage change is NULL when the previous cost is zero
or unavailable.

### Rolling Deviation

Current Daily Cost - Previous Seven-Day Average

### Rolling Z-Score

(Current Cost - Previous Seven-Day Average)
 / Previous Seven-Day Standard Deviation

The Z-score remains NULL when a valid rolling standard
deviation is unavailable or effectively zero.

## 5. Historical Window Handling

The previous seven observations are used for rolling
calculations.

The first seven observations of every service time series
do not have a complete historical window.

These incomplete values are retained as NULL rather than
being replaced with zero.

Negative effective costs are preserved.

## 6. Validation Results

Independent validation was performed on the generated
CSV and Parquet files.

| Validation | Result |
|---|---:|
| Total output records | 2,520 |
| Previous-day values | 2,506 |
| Rolling average values | 2,422 |
| Rolling standard deviation values | 2,422 |
| Incomplete rolling windows | 98 |
| Available rolling Z-scores | 2,422 |
| Invalid current costs | 0 |
| Invalid rolling windows | 0 |
| Duplicate aggregation keys | 0 |

## 7. Cost Reconciliation

The engineered dataset retains the original daily
effective and billed cost metrics.

The following checks passed:

- Effective cost totals reconciled with the input dataset.
- Billed cost totals reconciled with the input dataset.
- CSV and Parquet row counts matched.
- Historical service coverage remained complete.
- No duplicate aggregation keys were identified.

## 8. Generated Files

Python script:

src/engineer_anomaly_features.py

CSV dataset:

data/processed/cloud_cost_anomaly_features.csv

Parquet dataset:

data/processed/cloud_cost_anomaly_features.parquet

Feature engineering report:

reports/anomaly_feature_engineering_report.txt

## 9. Technology Stack

- Python
- DuckDB
- SQL Window Functions
- CSV
- Parquet

## 10. Final Outcome

The feature engineering pipeline was successfully
implemented and independently validated.

The resulting dataset contains 2,520 observations across
14 AWS and Azure service time series.

Historical cost features, rolling statistics,
percentage changes, and calendar indicators are now
available for the next stage of anomaly detection.

**Status: Successfully Completed**