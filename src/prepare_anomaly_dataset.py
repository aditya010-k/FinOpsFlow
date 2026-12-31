"""
FinOpsFlow - Week 4, Day 1
Daily Cloud Service Cost Dataset Preparation

Purpose:
- Read unified AWS and Azure billing data.
- Validate source data.
- Aggregate daily costs by cloud provider and service.
- Preserve negative costs and credits.
- Export CSV and Parquet datasets.
- Generate a data quality report.
"""

from pathlib import Path
import duckdb
import sys


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

SOURCE_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "unified_cloud_billing.parquet"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"

REPORT_DIR = PROJECT_ROOT / "reports"

CSV_OUTPUT = OUTPUT_DIR / "daily_service_cost_anomaly_dataset.csv"

PARQUET_OUTPUT = (
    OUTPUT_DIR / "daily_service_cost_anomaly_dataset.parquet"
)

REPORT_OUTPUT = REPORT_DIR / "day1_anomaly_data_quality_report.txt"


# --------------------------------------------------
# 2. REQUIRED COLUMNS
# --------------------------------------------------

REQUIRED_COLUMNS = [
    "CloudProvider",
    "ChargePeriodStart",
    "ResourceId",
    "ServiceName",
    "ServiceCategoryCandidate",
    "BillingCurrency",
    "EffectiveCostCandidate",
    "BilledCostCandidate",
]


def main():

    print("\n" + "=" * 65)
    print("FINOPSFLOW - WEEK 4 DAY 1")
    print("DAILY CLOUD SERVICE COST DATA PREPARATION")
    print("=" * 65)

    # Create output directories
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    # Verify source dataset
    if not SOURCE_FILE.exists():
        raise FileNotFoundError(
            f"Source dataset not found: {SOURCE_FILE}"
        )

    print("\n[1/7] Source dataset verified.")
    print("Source:", SOURCE_FILE)

    con = duckdb.connect(":memory:")

    try:

        source_path = (
            SOURCE_FILE.as_posix().replace("'", "''")
        )

        # --------------------------------------------------
        # 3. SCHEMA VALIDATION
        # --------------------------------------------------

        schema = con.execute(
            f"""
            DESCRIBE
            SELECT *
            FROM read_parquet('{source_path}')
            """
        ).fetchdf()

        available_columns = schema["column_name"].tolist()

        missing_columns = [
            column
            for column in REQUIRED_COLUMNS
            if column not in available_columns
        ]

        if missing_columns:
            raise ValueError(
                f"Missing required columns: {missing_columns}"
            )

        print("[2/7] Schema validation passed.")

        # --------------------------------------------------
        # 4. STANDARDIZED SOURCE VIEW
        # --------------------------------------------------

        con.execute(
            f"""
            CREATE TEMP VIEW clean_source AS

            SELECT
                TRY_CAST(ChargePeriodStart AS DATE)
                    AS cost_date,

                NULLIF(
                    TRIM(CAST(CloudProvider AS VARCHAR)), ''
                ) AS cloud_provider,

                NULLIF(
                    TRIM(CAST(ResourceId AS VARCHAR)), ''
                ) AS resource_id,

                NULLIF(
                    TRIM(CAST(ServiceName AS VARCHAR)), ''
                ) AS service_name,

                NULLIF(
                    TRIM(CAST(ServiceCategoryCandidate AS VARCHAR)), ''
                ) AS service_category,

                NULLIF(
                    TRIM(CAST(BillingCurrency AS VARCHAR)), ''
                ) AS billing_currency,

                TRY_CAST(
                    EffectiveCostCandidate AS DOUBLE
                ) AS effective_cost,

                TRY_CAST(
                    BilledCostCandidate AS DOUBLE
                ) AS billed_cost

            FROM read_parquet('{source_path}')
            """
        )

        # --------------------------------------------------
        # 5. DATA QUALITY CHECKS
        # --------------------------------------------------

        quality = con.execute(
            """
            SELECT

                COUNT(*) AS total_records,

                COUNT(*) FILTER (
                    WHERE cost_date IS NULL
                ) AS missing_dates,

                COUNT(*) FILTER (
                    WHERE cloud_provider IS NULL
                ) AS missing_providers,

                COUNT(*) FILTER (
                    WHERE resource_id IS NULL
                ) AS missing_resources,

                COUNT(*) FILTER (
                    WHERE service_name IS NULL
                ) AS missing_services,

                COUNT(*) FILTER (
                    WHERE service_category IS NULL
                ) AS missing_categories,

                COUNT(*) FILTER (
                    WHERE billing_currency IS NULL
                ) AS missing_currencies,

                COUNT(*) FILTER (
                    WHERE effective_cost IS NULL
                ) AS invalid_effective_costs,

                COUNT(*) FILTER (
                    WHERE billed_cost IS NULL
                ) AS invalid_billed_costs,

                COUNT(*) FILTER (
                    WHERE effective_cost < 0
                ) AS negative_cost_records,

                COUNT(DISTINCT cost_date)
                    AS distinct_dates,

                MIN(cost_date) AS start_date,

                MAX(cost_date) AS end_date,

                SUM(effective_cost)
                    AS source_effective_cost,

                SUM(billed_cost)
                    AS source_billed_cost

            FROM clean_source
            """
        ).fetchdf()

        q = quality.iloc[0]

        print("[3/7] Data quality checks completed.")

        critical_columns = [
            "missing_dates",
            "missing_providers",
            "missing_resources",
            "missing_services",
            "missing_categories",
            "missing_currencies",
            "invalid_effective_costs",
            "invalid_billed_costs",
        ]

        for column in critical_columns:
            if int(q[column]) > 0:
                raise ValueError(
                    f"Data quality failure: {column} "
                    f"has {q[column]} records."
                )

        # Validate cloud provider names
        providers = [
            row[0]
            for row in con.execute(
                """
                SELECT DISTINCT cloud_provider
                FROM clean_source
                ORDER BY cloud_provider
                """
            ).fetchall()
        ]

        if set(providers) != {"AWS", "Azure"}:
            raise ValueError(
                f"Unexpected cloud providers: {providers}"
            )

        currencies = [
            row[0]
            for row in con.execute(
                """
                SELECT DISTINCT billing_currency
                FROM clean_source
                ORDER BY billing_currency
                """
            ).fetchall()
        ]

        if len(currencies) == 0:
            raise ValueError("No billing currencies found.")

        # --------------------------------------------------
        # 6. DAILY SERVICE COST AGGREGATION
        # --------------------------------------------------

        con.execute(
            """
            CREATE TEMP TABLE daily_service_cost AS

            SELECT

                cost_date,

                cloud_provider,

                service_name,

                service_category,

                billing_currency,

                COUNT(*) AS billing_record_count,

                COUNT(DISTINCT resource_id)
                    AS unique_resource_count,

                SUM(
                    CASE
                        WHEN effective_cost > 0
                        THEN effective_cost
                        ELSE 0
                    END
                ) AS positive_effective_cost,

                SUM(
                    CASE
                        WHEN effective_cost < 0
                        THEN effective_cost
                        ELSE 0
                    END
                ) AS negative_effective_cost,

                SUM(effective_cost)
                    AS net_effective_cost,

                SUM(billed_cost)
                    AS total_billed_cost,

                COUNT(*) FILTER (
                    WHERE effective_cost < 0
                ) AS negative_cost_records

            FROM clean_source

            GROUP BY
                cost_date,
                cloud_provider,
                service_name,
                service_category,
                billing_currency
            """
        )

        print("[4/7] Daily service cost aggregation completed.")

        # --------------------------------------------------
        # 7. AGGREGATED DATA VALIDATION
        # --------------------------------------------------

        summary = con.execute(
            """
            SELECT

                COUNT(*) AS output_records,

                COUNT(DISTINCT cloud_provider)
                    AS cloud_providers,

                COUNT(DISTINCT service_name)
                    AS service_names,

                COUNT(DISTINCT cost_date)
                    AS distinct_dates,

                COUNT(DISTINCT CONCAT(
                    cloud_provider, '|',
                    service_name, '|',
                    service_category, '|',
                    billing_currency
                )) AS service_series,

                SUM(billing_record_count)
                    AS source_records_represented,

                SUM(net_effective_cost)
                    AS output_effective_cost,

                SUM(total_billed_cost)
                    AS output_billed_cost,

                SUM(negative_cost_records)
                    AS output_negative_cost_records

            FROM daily_service_cost
            """
        ).fetchdf()

        s = summary.iloc[0]

        # Every service should have an observation
        # for every date in the source date range.

        coverage = con.execute(
            """
            SELECT

                cloud_provider,
                service_name,
                service_category,
                billing_currency,

                COUNT(DISTINCT cost_date) AS active_days

            FROM daily_service_cost

            GROUP BY
                cloud_provider,
                service_name,
                service_category,
                billing_currency
            """
        ).fetchdf()

        incomplete_series = coverage[
            coverage["active_days"] != int(q["distinct_dates"])
        ]

        if not incomplete_series.empty:
            raise ValueError(
                "Some service time series have missing dates. "
                "Inspect the coverage output."
            )

        # Verify the original and aggregated totals.
        tolerance = max(
            0.000001,
            abs(float(q["source_effective_cost"])) * 1e-9
        )

        effective_difference = abs(
            float(q["source_effective_cost"])
            - float(s["output_effective_cost"])
        )

        billed_difference = abs(
            float(q["source_billed_cost"])
            - float(s["output_billed_cost"])
        )

        if effective_difference > tolerance:
            raise ValueError(
                "Effective cost reconciliation failed."
            )

        if billed_difference > tolerance:
            raise ValueError(
                "Billed cost reconciliation failed."
            )

        if int(s["source_records_represented"]) != int(q["total_records"]):
            raise ValueError(
                "Source record count reconciliation failed."
            )

        if (
            int(s["output_negative_cost_records"])
            != int(q["negative_cost_records"])
        ):
            raise ValueError(
                "Negative cost record reconciliation failed."
            )

        expected_rows = (
            int(s["service_series"]) * int(s["distinct_dates"])
        )

        if int(s["output_records"]) != expected_rows:
            raise ValueError(
                "Daily output is not complete for all service series."
            )

        print("[5/7] Aggregated data validation passed.")

        # --------------------------------------------------
        # 8. EXPORT CSV AND PARQUET
        # --------------------------------------------------

        # Only replace our own generated output files.

        for output_file in [CSV_OUTPUT, PARQUET_OUTPUT]:

            if output_file.exists():
                output_file.unlink()

        csv_path = CSV_OUTPUT.as_posix().replace("'", "''")
        parquet_path = (
            PARQUET_OUTPUT.as_posix().replace("'", "''")
        )

        con.execute(
            f"""
            COPY (
                SELECT *
                FROM daily_service_cost
                ORDER BY
                    cost_date,
                    cloud_provider,
                    service_name
            )
            TO '{csv_path}'
            (HEADER, DELIMITER ',')
            """
        )

        con.execute(
            f"""
            COPY (
                SELECT *
                FROM daily_service_cost
                ORDER BY
                    cost_date,
                    cloud_provider,
                    service_name
            )
            TO '{parquet_path}'
            (FORMAT PARQUET, COMPRESSION ZSTD)
            """
        )

        print("[6/7] CSV and Parquet files exported.")

        # --------------------------------------------------
        # 9. QUALITY REPORT
        # --------------------------------------------------

        provider_summary = con.execute(
            """
            SELECT

                cloud_provider,

                COUNT(DISTINCT service_name) AS services,

                SUM(billing_record_count) AS billing_records,

                SUM(net_effective_cost) AS net_effective_cost,

                SUM(negative_cost_records) AS negative_records

            FROM daily_service_cost

            GROUP BY cloud_provider

            ORDER BY cloud_provider
            """
        ).fetchdf()

        lines = [
            "FINOPSFLOW - WEEK 4 DAY 1",
            "DAILY SERVICE COST DATA QUALITY REPORT",
            "=" * 55,
            "",
            "SOURCE DATA",
            f"Total billing records: {q['total_records']}",
            f"Start date: {q['start_date']}",
            f"End date: {q['end_date']}",
            f"Distinct dates: {q['distinct_dates']}",
            f"Cloud providers: {', '.join(providers)}",
            f"Currencies: {', '.join(currencies)}",
            "",
            "DATA QUALITY",
            f"Missing dates: {q['missing_dates']}",
            f"Missing providers: {q['missing_providers']}",
            f"Missing resources: {q['missing_resources']}",
            f"Missing services: {q['missing_services']}",
            f"Missing categories: {q['missing_categories']}",
            f"Missing currencies: {q['missing_currencies']}",
            f"Invalid effective costs: {q['invalid_effective_costs']}",
            f"Invalid billed costs: {q['invalid_billed_costs']}",
            f"Negative effective cost records: {q['negative_cost_records']}",
            "",
            "AGGREGATION",
            f"Output records: {s['output_records']}",
            f"Service time series: {s['service_series']}",
            f"Unique service names: {s['service_names']}",
            f"Distinct dates: {s['distinct_dates']}",
            f"Expected output records: {expected_rows}",
            f"Incomplete time series: {len(incomplete_series)}",
            "",
            "COST RECONCILIATION",
            f"Source effective cost: {q['source_effective_cost']}",
            f"Output effective cost: {s['output_effective_cost']}",
            f"Source billed cost: {q['source_billed_cost']}",
            f"Output billed cost: {s['output_billed_cost']}",
            f"Effective cost difference: {effective_difference}",
            f"Billed cost difference: {billed_difference}",
            "",
            "PROVIDER-WISE SUMMARY",
            provider_summary.to_string(index=False),
            "",
            "NEGATIVE COSTS",
            "Negative cost records were retained as credits/adjustments.",
            "They were not removed or converted to positive values.",
            "",
            "ANOMALY DETECTION GRAIN",
            "Daily CloudProvider + ServiceName + ServiceCategory + Currency",
            "",
            "OUTPUT FILES",
            str(CSV_OUTPUT),
            str(PARQUET_OUTPUT),
            "",
            "FINAL STATUS: SUCCESS",
        ]

        REPORT_OUTPUT.write_text(
            "\n".join(lines),
            encoding="utf-8"
        )

        print("[7/7] Quality report generated.")

        # --------------------------------------------------
        # 10. FINAL RESULTS
        # --------------------------------------------------

        print("\n" + "=" * 65)
        print("DAY 1 DATA PREPARATION COMPLETED SUCCESSFULLY")
        print("=" * 65)

        print("\nSOURCE RECORDS:", q["total_records"])
        print("OUTPUT RECORDS:", s["output_records"])
        print("SERVICE SERIES:", s["service_series"])
        print("DATE COVERAGE:", s["distinct_dates"])
        print("NEGATIVE COST RECORDS RETAINED:", q["negative_cost_records"])

        print("\nGENERATED FILES:")

        for output_file in [
            CSV_OUTPUT,
            PARQUET_OUTPUT,
            REPORT_OUTPUT
        ]:
            print(
                f"\n{output_file.relative_to(PROJECT_ROOT)}"
            )
            if output_file.exists():
                print("Size:", output_file.stat().st_size, "bytes")

        print("\nSAMPLE OUTPUT:")

        sample = con.execute(
            """
            SELECT *
            FROM daily_service_cost
            ORDER BY cost_date, cloud_provider, service_name
            LIMIT 10
            """
        ).fetchdf()

        print(sample.to_string(index=False))

        print("\nALL VALIDATIONS PASSED.")
        print("DAY 1 DATASET PREPARATION SUCCESSFUL!")

    finally:
        con.close()


if __name__ == "__main__":

    try:
        main()

    except Exception as error:
        print("\nDAY 1 PREPARATION FAILED!")
        print("Reason:", error)
        sys.exit(1)