# Cloud Cost Anomaly Detection – Data Preparation

## 1. Project Overview

This module prepares AWS and Azure cloud billing data
for automated cloud cost anomaly detection.

The objective is to transform raw billing records into
a structured daily service-level cost dataset using
Python and DuckDB.

## 2. Data Sources

Source Dataset:

data/processed/unified_cloud_billing.parquet

Cloud Providers:
- AWS
- Microsoft Azure

Dataset Statistics:

| Metric | Value |
|---|---:|
| Total Billing Records | 200,000 |
| AWS Records | 100,000 |
| Azure Records | 100,000 |
| Date Range | 2026-06-15 to 2026-12-11 |
| Unique Dates | 180 |
| Currency | USD |

## 3. Data Quality Assessment

The source dataset was inspected for missing values,
invalid costs and duplicate resource identifiers.

| Validation | Result |
|---|---:|
| Missing Dates | 0 |
| Missing Providers | 0 |
| Missing Resources | 0 |
| Missing Service Names | 0 |
| Missing Categories | 0 |
| Missing Currencies | 0 |
| Invalid Effective Costs | 0 |
| Negative Effective Cost Records | 4,514 |

Negative effective costs were retained to preserve
legitimate credits and billing adjustments.

## 4. Data Aggregation Strategy

Each Resource ID appears only once in the source
dataset. Therefore, individual resource-level
historical anomaly detection is not suitable.

The selected aggregation level is:

- Cost Date
- Cloud Provider
- Service Name
- Service Category
- Billing Currency

Daily metrics generated:

- Billing Record Count
- Unique Resource Count
- Positive Effective Cost
- Negative Effective Cost
- Net Effective Cost
- Total Billed Cost
- Negative Cost Record Count

## 5. Technology Stack

- Python
- DuckDB
- Pandas
- CSV
- Parquet

## 6. Generated Files

Python Script:

src/prepare_anomaly_dataset.py

CSV Dataset:

data/processed/daily_service_cost_anomaly_dataset.csv

Parquet Dataset:

data/processed/daily_service_cost_anomaly_dataset.parquet

Data Quality Report:

reports/day1_anomaly_data_quality_report.txt

## 7. Aggregated Dataset Results

| Metric | Result |
|---|---:|
| Total Output Records | 2,520 |
| Cloud Providers | 2 |
| Service Time Series | 14 |
| Daily Observations | 180 |
| Duplicate Aggregation Keys | 0 |
| Missing Output Values | 0 |

Expected Records:

14 Service Series × 180 Days = 2,520 Records

## 8. Data Validation and Reconciliation

Independent validation was performed on the generated
CSV and Parquet datasets.

The following checks were successfully completed:

- CSV and Parquet row counts matched.
- Source billing records reconciled to 200,000.
- Effective cost totals reconciled.
- Billed cost totals reconciled.
- Negative cost records were preserved.
- No duplicate aggregation keys were found.
- No missing output values were found.
- All service time series had complete 180-day coverage.

## 9. Final Outcome

The cloud billing data preparation pipeline was
successfully implemented using Python and DuckDB.

A validated dataset containing 2,520 daily service-level
cost observations was generated for subsequent
feature engineering and anomaly detection.

The prepared dataset provides the foundation for
identifying unexpected cloud spending patterns
across AWS and Azure services.

**Status: Successfully Completed**