
# FinOpsFlow - Unit Economics

## 1. Project Overview

This implementation extends the existing FinOpsFlow
cloud cost analytics pipeline by introducing Daily Active
Users (DAU) data and shared database cost allocation.

The objective is to calculate the average daily
database cost per active user using dbt and DuckDB.

## 2. Data Sources

### Cloud Billing Data
- AWS and Azure unified billing records.
- Existing billing database: DuckDB.
- Billing table: stg_cloud_billing.
- Billing period: 2026-06-15 to 2026-12-11.
- Database billing currency: USD.

### Daily Active Users
- File: data/raw/usage/daily_active_users.csv
- Source: Synthetic user activity data.
- Total records: 180.
- Unique activity dates: 180.
- Minimum DAU: 10,445.
- Maximum DAU: 15,454.

DAU values are synthetic and are not actual customer
usage measurements.

## 3. Data Engineering

Python scripts:

- src/generate_dau_dataset.py
- src/ingest_dau_to_duckdb.py

The generated DAU dataset is validated and ingested
into DuckDB as daily_active_users.

Validation results:
- 180 records loaded.
- 180 unique dates.
- 0 duplicate dates.
- 0 unmatched billing dates.

## 4. dbt Models

### Staging
- stg_cloud_billing
- stg_daily_active_users

### Analytical Models
- daily_database_cost
- daily_unit_economics

The daily_database_cost model aggregates AWS and
Azure database and compute costs by date and currency.

Compute costs are retained as separate metrics.

The daily_unit_economics model allocates shared
database costs across daily active users.

## 5. Unit Economics Calculation

Cost per Active User is calculated as:

Cost per Active User =
Daily Shared Database Cost / Daily Active Users

Formula:

Daily Database Cost =
AWS Database Cost + Azure Database Cost

Compute expenditure is not included in the
database cost-per-user calculation.

This represents average allocated unit cost,
not an individual customer's actual bill.

## 6. Validation Results

### Database Cost Summary

- Total database cost: $630,490.76
- AWS database cost: $286,950.24
- Azure database cost: $343,540.52

Compute cost is reported separately:
- Total compute cost: $898,276.35

### Unit Economics Results

- Daily output records: 180
- Unique dates: 180
- Minimum cost per active user: $0.186197
- Maximum cost per active user: $0.390680
- Invalid DAU records: 0
- Null unit costs: 0

### Cost Reconciliation

Source database cost: $630,490.76
Allocated database cost: $630,490.76
Reconciliation difference: $0.00

## 7. dbt Testing

- DAU source tests: 4 passed.
- Week 3 model tests: 12 passed.
- Full dbt build: 33 steps passed.
- Errors: 0.
- Warnings: 0.

## 8. Technology Stack

- Python
- DuckDB
- dbt
- SQL
- CSV
- Git and GitHub

## 9. Conclusion

Week 3 introduces a DAU ingestion pipeline and
a dbt-based unit economics calculation to FinOpsFlow.

The daily shared database costs from AWS and Azure
are allocated using daily active user counts.

The resulting model produces 180 daily analytical
records with zero cost reconciliation difference.
