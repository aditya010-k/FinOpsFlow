# FinOpsFlow - Unit Economics and Cloud Cost Analytics

## 1. Project Overview

FinOpsFlow extends its AWS and Azure cloud billing analytics pipeline
with Daily Active Users (DAU) data and shared cloud cost allocation.

The objective is to calculate database cost, compute cost, and combined
cloud cost per active user using Python, DuckDB, dbt, and Apache Superset.

## 2. Data Sources

### Cloud Billing Data
- Cloud providers: AWS and Azure.
- Source model: stg_cloud_billing.
- Billing period: 2026-06-15 to 2026-12-11.
- Billing currency: USD.
- Database and compute costs are aggregated separately.

### Daily Active Users
- Source file: data/raw/usage/daily_active_users.csv
- Source type: Synthetic user activity data.
- Total records: 180.
- Unique activity dates: 180.
- Minimum DAU: 10,445.
- Maximum DAU: 15,454.

DAU values are synthetic and do not represent actual customer
usage measurements.

## 3. Data Engineering

Python scripts:
- src/generate_dau_dataset.py
- src/ingest_dau_to_duckdb.py

The generated DAU dataset is ingested into DuckDB as
daily_active_users.

Validation results:
- 180 records loaded.
- 180 unique dates.
- 0 duplicate dates.
- 0 unmatched billing dates.

## 4. dbt Models

### Staging Models
- stg_cloud_billing
- stg_daily_active_users

### Analytical Models
- daily_database_cost
- daily_unit_economics

The daily_database_cost model aggregates AWS and Azure
database and compute expenditure by date and currency.

The daily_unit_economics model joins the daily cost data
with Daily Active Users using the activity date.

It retains database and compute expenditure separately
and calculates their combined cost per active user.

## 5. Unit Economics Calculation

### Database Cost

Database Cost =
AWS Database Cost + Azure Database Cost

### Compute Cost

Compute Cost =
AWS Compute Cost + Azure Compute Cost

### Combined Shared Cost

Combined Shared Cost =
Database Cost + Compute Cost

### Per-User Calculations

Database Cost per Active User =
Daily Database Cost / Daily Active Users

Compute Cost per Active User =
Daily Compute Cost / Daily Active Users

Total Cost per Active User =
Combined Shared Cost / Daily Active Users

NULLIF is used in the denominator to prevent division by zero.

These calculations represent average daily allocated
unit costs, not an individual customer's actual bill.

## 6. Validation and Reconciliation Results

### Database Cost Summary
- Total database cost: $630,490.76
- AWS database cost: $286,950.24
- Azure database cost: $343,540.52

### Compute Cost Summary
- Total compute cost: $898,276.35

### Combined Cloud Cost
- Total combined cost: $1,528,767.11
- Daily output records: 180
- Unique dates: 180

### Unit Economics Results
- Average daily cost per active user: $0.651362
- Minimum daily cost per active user: $0.495608
- Maximum daily cost per active user: $0.913886
- Invalid DAU records: 0
- Database formula mismatches: 0
- Compute formula mismatches: 0
- Combined formula mismatches: 0

### Cost Reconciliation
- Source database cost: $630,490.76
- Allocated database cost: $630,490.76
- Source compute cost: $898,276.35
- Allocated compute cost: $898,276.35
- Combined allocation difference: $0.00

## 7. dbt Testing

Final dbt build results:
- Total successful build steps: 39
- Table models: 5
- View models: 2
- Data tests: 32
- PASS: 39
- WARN: 0
- ERROR: 0
- SKIP: 0

Execution completed successfully.

## 8. Dashboard and Analytics

Apache Superset is connected to the updated DuckDB
compatibility database.

Dashboard:
FinOpsFlow Cloud Cost Intelligence Dashboard

Dashboard components:
- Daily Active Users Trend
- Daily Cost per Active User Trend
- AWS vs Azure Daily Database Cost Comparison
- Total Cloud Cost KPI
- Average Daily Active Users KPI
- Average Cost per Active User KPI
- Interactive Cost Date Range filter

Verified KPI values:
- Total Cloud Cost: $1,528,767.11
- Average Daily Active Users: 13,142
- Average Cost per Active User: $0.651

Dashboard exports:
- reports/finopsflow_dashboard.pdf
- superset/exports/finopsflow_dashboard_export_updated.zip

## 9. Technology Stack

- Python
- DuckDB
- dbt
- SQL
- Apache Superset
- CSV
- Git and GitHub

## 10. Conclusion

FinOpsFlow combines cloud billing data from AWS and Azure
with daily synthetic active user data to calculate cloud
cost unit economics.

Database and compute expenditure are allocated across
daily active users using dbt analytical models.

The resulting analytical model contains 180 daily records,
with zero formula mismatches and zero cost reconciliation
difference.

Apache Superset provides an interactive dashboard for
monitoring cloud expenditure, usage, and cost per active user.
